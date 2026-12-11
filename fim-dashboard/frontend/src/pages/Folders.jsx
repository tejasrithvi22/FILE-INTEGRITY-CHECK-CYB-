import { useState } from "react";
import { api } from "../api.js";
import { Empty, Problem, useLive, when } from "../ui.jsx";

export default function Folders({ isAdmin }) {
  const { data, error, reload } = useLive(() => api.get("/folders"));
  const [path, setPath] = useState("");
  const [failure, setFailure] = useState("");

  const run = async (action) => {
    try { await action(); setFailure(""); reload(); } catch (e) { setFailure(e.message); }
  };

  return (
    <>
      <header><h1>Monitored folders</h1></header>
      <p className="muted">Every scan checks these folders for modified, deleted and newly added files. Allowed locations: {data?.roots.join(", ")}</p>
      <Problem text={failure || error} />
      {isAdmin && (
        <form className="filters" onSubmit={(e) => { e.preventDefault(); run(async () => { await api.post("/folders", { path }); setPath(""); }); }}>
          <input value={path} onChange={(e) => setPath(e.target.value)} required placeholder="Full folder path on the server" aria-label="Folder path" />
          <button className="primary">Monitor folder</button>
        </form>
      )}
      {!data?.folders.length ? <Empty>No folders yet. Enter the first allowed location above to try it.</Empty> : (
        <div className="scroll">
          <table>
            <thead><tr><th>Folder</th><th>Files</th><th>Need review</th><th>Added</th><th /></tr></thead>
            <tbody>
              {data.folders.map((d) => (
                <tr key={d.id}>
                  <td><code>{d.path}</code></td>
                  <td>{d.files}</td>
                  <td>{d.issues}</td>
                  <td>{when(d.added_at)}</td>
                  <td>{isAdmin && <button className="danger" onClick={() => confirm("Stop monitoring this folder? Files on disk are not touched.") && run(() => api.del(`/folders/${d.id}`))}>Remove</button>}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  );
}
