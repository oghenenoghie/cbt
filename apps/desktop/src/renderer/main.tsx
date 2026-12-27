import { StrictMode, useCallback, useEffect, useState } from "react";
import { createRoot } from "react-dom/client";

import type { LabStatus } from "../shared/api";
import { call } from "./lab";
import { Room } from "./Room";
import { Setup } from "./Setup";
import { Staff } from "./Staff";
import { ErrorText } from "./ui";

/** Which side to show: setting up, the exam room (students), or the staff side (after the PIN). */
function App() {
  const [status, setStatus] = useState<LabStatus | null>(null);
  const [error, setError] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    try {
      setStatus(await call("status"));
    } catch (caught) {
      setError((caught as Error).message);
    }
  }, []);
  useEffect(() => {
    void refresh();
  }, [refresh]);

  // The staff side closes by itself after a while: notice, and go back to the exam room.
  useEffect(() => {
    if (!status?.staff) return;
    const timer = window.setInterval(() => void refresh(), 60_000);
    return () => window.clearInterval(timer);
  }, [status?.staff, refresh]);

  let screen: React.ReactNode = null;
  if (error) screen = <ErrorText error={error} />;
  else if (!status) screen = null;
  else if (!status.registered) screen = <Setup status={status} onChanged={setStatus} />;
  else if (status.staff) screen = <Staff status={status} onLocked={setStatus} />;
  else screen = <Room status={status} onStaff={setStatus} />;

  return (
    <div className="app-shell">
      <header className="brand-bar">
        <img className="brand-logo" src="aqvessa-lockup-dark.png" alt="Aqvessa Technologies" />
        <span className="brand-product">Intelligent CBT Lab</span>
      </header>
      <div className="app-content">{screen}</div>
    </div>
  );
}

const root = document.getElementById("root");
if (root) {
  createRoot(root).render(
    <StrictMode>
      <App />
    </StrictMode>,
  );
}
