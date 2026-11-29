// Step 4: an AG-UI agent for assistant-ui that runs in the page and talks to Python through our bridge.
// assistant-ui's AG-UI runtime drives any @ag-ui/client agent. This one starts a run by sending your newest message
// to Python, or answers an approval pause by calling Python's respond() with the fingerprint the card showed. Either
// way, Python runs the agent and pushes the events back; they're handed on until the run finishes.
// Python keeps the conversation history (manage_message_history="server"), so only the newest message is sent.
import { AbstractAgent } from "@ag-ui/client";
import { Observable } from "rxjs";

function newestUserText(messages) {
  const users = (messages || []).filter((m) => m.role === "user");
  const last = users[users.length - 1];
  if (!last) { return ""; }
  if (typeof last.content === "string") { return last.content; }
  return (last.content || []).filter((p) => p.type === "text").map((p) => p.text).join("\n");
}

export class BridgeAgent extends AbstractAgent {
  constructor(bridge) {
    super();
    this.bridge = bridge;
  }

  run(input) {
    const bridge = this.bridge;
    return new Observable((subscriber) => {
      let finished = false;
      const stop = bridge.subscribe((event) => {
        if (finished) { return; }
        let ev = event;
        if (ev.type === "RUN_STARTED" || ev.type === "RUN_FINISHED" || ev.type === "RUN_ERROR") {
          ev = Object.assign({}, ev, { threadId: input.threadId, runId: input.runId });  // the client's own IDs
        }
        subscriber.next(ev);
        if (ev.type === "RUN_FINISHED" || ev.type === "RUN_ERROR") {
          finished = true;
          stop();
          subscriber.complete();
        }
      });
      const resume = input.resume || [];
      let request;
      if (resume.length) {
        const entry = resume[0];
        const payload = entry.payload || {};
        const approved = entry.status === "resolved" && payload.approved === true;
        request = bridge.respond(entry.interruptId, approved, payload.digest,
                                 approved ? null : (payload.reason || (entry.status === "cancelled" ? "Cancelled." : "Declined.")));
      } else {
        request = bridge.send(newestUserText(input.messages));
      }
      Promise.resolve(request).then((reply) => {
        if (reply && reply.ok === false && !finished) {  // Python turned the request away: say why
          finished = true;
          stop();
          subscriber.error(new Error("Not accepted: " + reply.reason));
        }
      }, () => {});
      return () => { finished = true; stop(); };
    });
  }
}
