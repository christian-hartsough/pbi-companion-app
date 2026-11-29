// Step 4, candidate 1: assistant-ui with its AG-UI runtime, fed by our bridge agent.
// - Messages and the composer are assistant-ui's primitives (unstyled), with web4/chat.css for looks.
// - Assistant text is markdown, drawn by assistant-ui's markdown part (react-markdown, which doesn't render raw HTML).
// - A proposed change shows inline, where the model proposed it. While the run waits on it, the card gives
//   Approve and Decline. The answer goes through assistant-ui's interrupt hook, and our bridge agent turns it into
//   Python's respond(), with the fingerprint the card showed.
import React, { useMemo, useState } from "react";
import { createRoot } from "react-dom/client";
import { AssistantRuntimeProvider, ComposerPrimitive, MessagePrimitive, ThreadPrimitive } from "@assistant-ui/react";
import { MarkdownTextPrimitive } from "@assistant-ui/react-markdown";
import { useAgUiInterrupts, useAgUiRuntime, useAgUiSubmitInterruptResponses } from "@assistant-ui/react-ag-ui";
import { createBridge } from "./bridge.js";
import { BridgeAgent } from "./bridge-agent.js";
import { startPage } from "./page.js";

const bridge = createBridge();
const agent = new BridgeAgent(bridge);
let runtimeRef = null;
const page = startPage(bridge, {
  name: "assistant-ui",
  sendMessage: (text) => runtimeRef.thread.append(text),
  thread: () => document.querySelector(".thread"),
  newestCard: () => { const all = document.querySelectorAll("[data-card]"); return all[all.length - 1] || null; }
});

function describe(args) {
  const name = args && args.name ? "\u201c" + args.name + "\u201d" : "";
  const what = ((args && args.operation) || "change") + " measure " + name;
  return what.charAt(0).toUpperCase() + what.slice(1) + (args && args.table ? " in table " + args.table : "") + ".";
}

function parseArgs(text) { try { return JSON.parse(text); } catch (error) { return null; } }

function ApprovalCard({ interrupt, args, argsText }) {
  const submit = useAgUiSubmitInterruptResponses();
  const [reason, setReason] = useState("");
  const [answered, setAnswered] = useState(false);
  const digest = (interrupt.metadata || {}).args_digest || "";
  function answer(approved) {
    setAnswered(true);
    const why = approved ? null : (reason.trim() || page.autoReason || "Declined in the window.");
    page.answered(interrupt.toolCallId, approved, why);
    submit([{ interruptId: interrupt.id, status: "resolved", payload: { approved: approved, digest: digest, reason: why } }])
      .catch((error) => { page.refused(error && error.message); setAnswered(false); });
  }
  return (
    <section className="card" data-card>
      <h3>Approve this change?</h3>
      <p>{describe(args)}</p>
      <pre className="call-args">{args ? JSON.stringify(args, null, 2) : argsText}</pre>
      <p className="fingerprint">Fingerprint of this exact change: {digest.slice(0, 16)}</p>
      <input className="reason" type="text" placeholder="Reason, if you decline (optional)" value={reason}
             onChange={(e) => setReason(e.target.value)} disabled={answered} />
      <div className="buttons">
        <button className="approve" data-approve onClick={() => answer(true)} disabled={answered}>Approve</button>
        <button className="decline" data-decline onClick={() => answer(false)} disabled={answered}>Decline</button>
      </div>
    </section>
  );
}

function ToolCall(props) {
  const interrupts = useAgUiInterrupts();
  const interrupt = interrupts.find((it) => it.toolCallId === props.toolCallId);
  const args = props.args || parseArgs(props.argsText || "");
  if (interrupt) { return <ApprovalCard interrupt={interrupt} args={args} argsText={props.argsText} />; }
  const result = props.result === undefined ? null : (typeof props.result === "string" ? props.result : JSON.stringify(props.result));
  return (
    <div className="call">
      <div className="call-title">Proposed change: {props.toolName}</div>
      <pre className="call-args">{args ? JSON.stringify(args, null, 2) : props.argsText}</pre>
      {result !== null && <p className="outcome">Result: {result}</p>}
    </div>
  );
}

const MarkdownText = () => <MarkdownTextPrimitive className="md" />;
const UserMessage = () => (
  <MessagePrimitive.Root className="bubble user"><MessagePrimitive.Parts /></MessagePrimitive.Root>
);
const AssistantMessage = () => (
  <MessagePrimitive.Root className="bubble assistant">
    <MessagePrimitive.Parts components={{ Text: MarkdownText, tools: { Fallback: ToolCall } }} />
  </MessagePrimitive.Root>
);

function App() {
  const runtime = useAgUiRuntime({ agent });
  runtimeRef = runtime;
  return (
    <AssistantRuntimeProvider runtime={runtime}>
      <ThreadPrimitive.Root className="thread-root">
        <ThreadPrimitive.Viewport className="thread" id="log">
          <ThreadPrimitive.Messages components={{ UserMessage, AssistantMessage }} />
        </ThreadPrimitive.Viewport>
        <ComposerPrimitive.Root className="composer">
          <ComposerPrimitive.Input className="input" id="input" placeholder="Ask for a change, then press Enter" />
          <ComposerPrimitive.Send className="send" id="send">Send</ComposerPrimitive.Send>
        </ComposerPrimitive.Root>
      </ThreadPrimitive.Root>
    </AssistantRuntimeProvider>
  );
}

createRoot(document.getElementById("app")).render(<App />);
