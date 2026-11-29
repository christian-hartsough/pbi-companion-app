// The footprint gate's stand-in AG-UI agent: it streams a short reply with no server, so each library's chat can
// run on its own in a page. Copied next to each candidate's entry by check_gate.py.
import { AbstractAgent, EventType } from "@ag-ui/client";
import { Observable } from "rxjs";

export class StubAgent extends AbstractAgent {
  run(input) {
    return new Observable((subscriber) => {
      const id = "m-" + Math.random().toString(36).slice(2);
      const words = "The Contoso sales model has a Sales table and tables for Date and Product.".split(" ");
      const events = [{ type: EventType.RUN_STARTED, threadId: input.threadId, runId: input.runId },
                      { type: EventType.TEXT_MESSAGE_START, messageId: id, role: "assistant" },
                      ...words.map((w) => ({ type: EventType.TEXT_MESSAGE_CONTENT, messageId: id, delta: w + " " })),
                      { type: EventType.TEXT_MESSAGE_END, messageId: id },
                      { type: EventType.RUN_FINISHED, threadId: input.threadId, runId: input.runId }];
      let i = 0;
      const timer = setInterval(() => {
        if (i >= events.length) { clearInterval(timer); subscriber.complete(); return; }
        subscriber.next(events[i++]);
      }, 15);
      return () => clearInterval(timer);
    });
  }
}
