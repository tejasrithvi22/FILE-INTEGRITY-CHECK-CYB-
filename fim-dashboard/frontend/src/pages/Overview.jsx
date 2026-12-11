import { useState } from "react";
import { api } from "../api.js";
import { Empty, EventList, Problem, useLive, when } from "../ui.jsx";

const ORDER = ["intact", "modified", "missing", "unreadable", "new"];

export default function Overview({ isAdmin }) {
  const { data, error, reload } = useLive(() => Promise.all([api.get("/stats"), api.get("/timeline?limit=8")]));
  const [busy, setBusy] = useState(false);
  const [scanError, setScanError] = useState("");
  if (!data) return <Problem text={error} />;
  const [s, events] = data;
  const issues = s.total - (s.counts.intact || 0);
  const peak = Math.max(1, ...s.activity.map((d) => d.alerts));

  async function scan() {
    setBusy(true);
    try { await api.post("/scan"); await reload(); setScanError(""); }
    catch (e) { setScanError(e.message); }
    setBusy(false);
  }

  return (
    <>
      <header>
        <h1>Overview</h1>
        {isAdmin && <button className="primary" onClick={scan} disabled={busy}>{busy ? "Scanning…" : "Scan all files"}</button>}
      </header>
      <Problem text={scanError || error} />
      <section className={`verdict ${issues ? "bad" : s.total ? "good" : ""}`}>
        <h2>
          {!s.total ? "No files are being monitored yet"
            : issues ? `${issues} of ${s.total} files need review`
            : `All ${s.total} files match their baselines`}
        </h2>
        <p>Last full scan: {when(s.last_scan)}. Unreviewed alerts: {s.open_alerts}.</p>
        {s.total > 0 && (
          <>
            <div className="bar">
              {ORDER.filter((k) => s.counts[k]).map((k) => <i key={k} className={k} style={{ flexGrow: s.counts[k] }} />)}
            </div>
            <ul className="legend">
              {ORDER.map((k) => <li key={k}><i className={k} />{s.counts[k] || 0} {k}</li>)}
            </ul>
          </>
        )}
      </section>
      <div className="columns">
        <section className="panel">
          <h2>Alerts in the last 14 days</h2>
          {s.activity.every((d) => !d.alerts) ? <Empty>No alerts in this period.</Empty> : (
            <div className="chart">
              {s.activity.map((d) => (
                <div key={d.day} title={`${d.day}: ${d.alerts} alerts`}>
                  <span>{d.alerts || ""}</span>
                  <i style={{ height: `${(d.alerts / peak) * 130}px` }} />
                  <small>{d.day.slice(8)}</small>
                </div>
              ))}
            </div>
          )}
        </section>
        <section className="panel"><h2>Latest activity</h2><EventList events={events} /></section>
      </div>
    </>
  );
}
