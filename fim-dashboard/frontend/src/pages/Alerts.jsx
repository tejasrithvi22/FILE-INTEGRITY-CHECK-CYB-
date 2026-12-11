import { useState } from "react";
import { api } from "../api.js";
import { Empty, Problem, useLive, when } from "../ui.jsx";

export default function Alerts({ isAdmin }) {
  const { data, error, reload } = useLive(() => api.get("/alerts"));
  const [all, setAll] = useState(false);
  const [failure, setFailure] = useState("");
  const shown = (data || []).filter((a) => all || !a.acknowledged_at);

  return (
    <>
      <header>
        <h1>Alerts</h1>
        <label className="check"><input type="checkbox" checked={all} onChange={(e) => setAll(e.target.checked)} />Show reviewed alerts</label>
      </header>
      <Problem text={failure || error} />
      {!shown.length ? <Empty>No alerts waiting for review.</Empty> : (
        <ul className="alerts">
          {shown.map((a) => (
            <li key={a.id} className={a.acknowledged_at ? "done" : a.severity}>
              <span className={`badge ${a.severity}`}>{a.severity}</span>
              <div>
                <p>{a.message}</p>
                <small>{when(a.ts)}{a.acknowledged_at && `. Reviewed by ${a.acknowledged_by}, ${when(a.acknowledged_at)}`}</small>
              </div>
              {isAdmin && !a.acknowledged_at && (
                <button onClick={() => api.post(`/alerts/${a.id}/acknowledge`).then(reload).catch((e) => setFailure(e.message))}>Mark reviewed</button>
              )}
            </li>
          ))}
        </ul>
      )}
    </>
  );
}
