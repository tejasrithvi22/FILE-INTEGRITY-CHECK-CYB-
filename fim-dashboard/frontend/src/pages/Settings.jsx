import { useState } from "react";
import { api } from "../api.js";
import { Problem, useLive } from "../ui.jsx";

const INTERVALS = [[0, "Off"], [15, "Every 15 seconds"], [60, "Every minute"], [300, "Every 5 minutes"], [3600, "Every hour"]];

function Users() {
  const { data, error, reload } = useLive(() => api.get("/users"));
  const [failure, setFailure] = useState("");
  async function add(e) {
    e.preventDefault();
    const form = e.target;
    try { await api.post("/users", Object.fromEntries(new FormData(form))); form.reset(); setFailure(""); reload(); }
    catch (err) { setFailure(err.message); }
  }
  return (
    <section className="panel">
      <h2>People with access</h2>
      <ul className="people">{data?.map((u) => <li key={u.id}>{u.username}<span className="muted">{u.role}</span></li>)}</ul>
      <form className="filters" onSubmit={add}>
        <input name="username" placeholder="Username" required minLength={3} aria-label="Username" />
        <input name="password" type="password" placeholder="Password (8+ characters)" required minLength={8} aria-label="Password" />
        <select name="role" aria-label="Role"><option value="viewer">viewer</option><option value="admin">admin</option></select>
        <button className="primary">Add person</button>
      </form>
      <Problem text={failure || error} />
    </section>
  );
}

export default function Settings({ isAdmin }) {
  const { data, error, reload } = useLive(() => api.get("/settings"), [], 30000);
  const [failure, setFailure] = useState("");
  return (
    <>
      <header><h1>Settings</h1></header>
      <section className="panel">
        <h2>Automatic scanning</h2>
        <label>Check all files
          <select
            disabled={!isAdmin}
            value={data?.scan_interval ?? 60}
            onChange={(e) => api.put("/settings", { scan_interval: Number(e.target.value) }).then(reload).catch((x) => setFailure(x.message))}
          >
            {INTERVALS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
          </select>
        </label>
        <Problem text={failure || error} />
      </section>
      {isAdmin && <Users />}
    </>
  );
}
