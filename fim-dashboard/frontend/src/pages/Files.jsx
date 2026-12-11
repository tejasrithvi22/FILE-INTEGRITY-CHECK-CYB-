import { useEffect, useState } from "react";
import { api, download } from "../api.js";
import { Empty, EventList, Hash, Problem, Status, size, useLive, when } from "../ui.jsx";

function Detail({ id, isAdmin, onClose, onChange }) {
  const { data: f, error, reload } = useLive(() => api.get(`/files/${id}`), [id]);
  const [failure, setFailure] = useState("");
  useEffect(() => {
    const esc = (e) => e.key === "Escape" && onClose();
    addEventListener("keydown", esc);
    return () => removeEventListener("keydown", esc);
  }, [onClose]);

  const run = (action) => async () => {
    try { await action(); setFailure(""); await reload(); onChange(); }
    catch (e) { setFailure(e.message); }
  };

  async function newCopy(e) {
    const file = e.target.files[0];
    e.target.value = "";
    if (!file) return;
    const form = new FormData();
    form.append("file", file);
    await run(() => api.upload(`/files/${id}/version`, form))();
  }

  return (
    <aside className="drawer" aria-label="File details">
      <button className="close" onClick={onClose}>Close</button>
      <Problem text={failure || error} />
      {f && (
        <>
          <h2>{f.name}</h2>
          <p><Status value={f.status} /> {f.critical ? <span className="badge critical">Critical file</span> : null}</p>
          <p className="muted">{f.source === "upload" ? "Uploaded file" : f.path} ({size(f.size)}). Checked {when(f.last_checked)}.</p>

          <h3>Baseline SHA-256, saved {when(f.baseline_at)}</h3>
          <Hash value={f.baseline_hash} />
          <h3>Current SHA-256</h3>
          <Hash value={f.current_hash} against={f.baseline_hash} />

          {isAdmin && (
            <div className="actions">
              <button className="primary" onClick={run(() => api.post(`/files/${id}/check`))}>Check now</button>
              {f.source === "upload" && <label className="button">Compare a new copy<input type="file" hidden onChange={newCopy} /></label>}
              {["modified", "new"].includes(f.status) && (
                <button onClick={run(() => confirm("Trust the current content as the new baseline?") && api.post(`/files/${id}/accept`))}>
                  Accept as baseline
                </button>
              )}
              <button onClick={run(() => api.patch(`/files/${id}`, { critical: !f.critical }))}>
                {f.critical ? "Remove critical mark" : "Mark as critical"}
              </button>
              {f.source === "upload" && (
                <button className="danger" onClick={async () => {
                  if (!confirm(`Stop monitoring ${f.name} and delete its stored copy?`)) return;
                  try { await api.del(`/files/${id}`); onChange(); onClose(); } catch (e) { setFailure(e.message); }
                }}>Delete</button>
              )}
            </div>
          )}

          {f.diff && (
            <>
              <h3>What changed</h3>
              <pre className="diff">
                {f.diff.map((line, i) => (
                  <div key={i} className={line.startsWith("+") && !line.startsWith("+++") ? "add" : line.startsWith("-") && !line.startsWith("---") ? "del" : ""}>{line || " "}</div>
                ))}
              </pre>
            </>
          )}
          <h3>History of this file</h3>
          <EventList events={f.events} />
        </>
      )}
    </aside>
  );
}

export default function Files({ isAdmin }) {
  const { data: files, error, reload } = useLive(() => api.get("/files"));
  const [open, setOpen] = useState(null);
  const [search, setSearch] = useState("");
  const [status, setStatus] = useState("");
  const [critical, setCritical] = useState(false);
  const [dragging, setDragging] = useState(false);
  const [failure, setFailure] = useState("");

  async function send(list) {
    if (!list.length) return;
    const form = new FormData();
    [...list].forEach((f) => form.append("files", f));
    form.append("critical", critical);
    try { await api.upload("/files", form); setFailure(""); reload(); }
    catch (e) { setFailure(e.message); }
  }

  const shown = (files || []).filter(
    (f) => f.name.toLowerCase().includes(search.toLowerCase()) && (!status || f.status === status)
  );

  return (
    <>
      <header>
        <h1>Files</h1>
        <button onClick={() => download("/export/files", "integrity-report.csv").catch((e) => setFailure(e.message))}>Export report (CSV)</button>
      </header>
      <Problem text={failure || error} />
      {isAdmin && (
        <div
          className={`drop ${dragging ? "over" : ""}`}
          onDragOver={(e) => { e.preventDefault(); setDragging(true); }}
          onDragLeave={() => setDragging(false)}
          onDrop={(e) => { e.preventDefault(); setDragging(false); send(e.dataTransfer.files); }}
        >
          <span>Drop files here to record their SHA-256 baseline</span>
          <label className="button primary">Upload files<input type="file" multiple hidden onChange={(e) => { send(e.target.files); e.target.value = ""; }} /></label>
          <label className="check"><input type="checkbox" checked={critical} onChange={(e) => setCritical(e.target.checked)} />Mark as critical</label>
        </div>
      )}
      <div className="filters">
        <input placeholder="Search by file name" value={search} onChange={(e) => setSearch(e.target.value)} aria-label="Search by file name" />
        <select value={status} onChange={(e) => setStatus(e.target.value)} aria-label="Filter by status">
          <option value="">All statuses</option>
          {["modified", "missing", "unreadable", "new", "intact"].map((s) => <option key={s} value={s}>{s}</option>)}
        </select>
      </div>
      {!shown.length ? <Empty>{files?.length ? "No files match this filter." : "No files yet. Upload one or add a monitored folder."}</Empty> : (
        <div className="scroll">
          <table>
            <thead><tr><th>File</th><th>Status</th><th>Baseline SHA-256</th><th>Source</th><th>Last checked</th></tr></thead>
            <tbody>
              {shown.map((f) => (
                <tr key={f.id} onClick={() => setOpen(f.id)}>
                  <td><button className="link">{f.name}</button>{f.critical ? <span className="badge critical">Critical</span> : null}</td>
                  <td><Status value={f.status} /></td>
                  <td><code>{f.baseline_hash.slice(0, 16)}…</code></td>
                  <td>{f.source === "upload" ? "Upload" : "Folder"}</td>
                  <td>{when(f.last_checked)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {open && <Detail id={open} isAdmin={isAdmin} onClose={() => setOpen(null)} onChange={reload} />}
    </>
  );
}
