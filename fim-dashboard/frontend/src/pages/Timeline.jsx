import { useState } from "react";
import { api, download } from "../api.js";
import { EventList, Problem, useLive } from "../ui.jsx";

const TYPES = ["baseline", "modified", "missing", "new", "restored", "accepted", "scan", "acknowledged", "login_failed"];

export default function Timeline() {
  const [type, setType] = useState("");
  const [chain, setChain] = useState(null);
  const [failure, setFailure] = useState("");
  const { data, error } = useLive(() => api.get(`/timeline?type=${type}`), [type]);
  const fail = (e) => setFailure(e.message);

  return (
    <>
      <header>
        <h1>Timeline</h1>
        <div className="actions">
          <button onClick={() => api.get("/audit/verify").then(setChain).catch(fail)}>Verify audit log</button>
          <button onClick={() => download("/export/timeline", "audit-timeline.csv").catch(fail)}>Export CSV</button>
        </div>
      </header>
      <Problem text={failure || error} />
      {chain && (
        <p className={`notice ${chain.valid ? "good" : "bad"}`} role="status">
          {chain.valid
            ? `Audit log is unbroken: ${chain.checked} linked entries verified.`
            : `Audit log was altered. The chain breaks at entry ${chain.broken_at}.`}
        </p>
      )}
      <div className="filters">
        <select value={type} onChange={(e) => setType(e.target.value)} aria-label="Filter by event type">
          <option value="">All events</option>
          {TYPES.map((t) => <option key={t} value={t}>{t.replace("_", " ")}</option>)}
        </select>
      </div>
      <section className="panel"><EventList events={data || []} /></section>
    </>
  );
}
