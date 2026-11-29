// A minimal CopilotKit chat (its v2 API): the stand-in agent as a self-managed agent, so no runtime server is needed.
import React, { useMemo } from "react";
import { createRoot } from "react-dom/client";
import { CopilotChat, CopilotKitProvider } from "@copilotkit/react-core/v2";
import "@copilotkit/react-core/v2/styles.css";
import { StubAgent } from "./stub-agent.js";

function App() {
  const agents = useMemo(() => ({ default: new StubAgent() }), []);
  return (
    <CopilotKitProvider selfManagedAgents={agents} showDevConsole={false} enableInspector={false}>
      <CopilotChat />
    </CopilotKitProvider>
  );
}

createRoot(document.getElementById("root")).render(<App />);
