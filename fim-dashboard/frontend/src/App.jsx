import { useEffect, useState } from "react";
import { api, getSession, setSession } from "./api.js";
import { Problem, useLive } from "./ui.jsx";
import Overview from "./pages/Overview.jsx";
import Files from "./pages/Files.jsx";
import Folders from "./pages/Folders.jsx";
import Alerts from "./pages/Alerts.jsx";
import Timeline from "./pages/Timeline.jsx";
import Settings from "./pages/Settings.jsx";

const PAGES = { overview: Overview, files: Files, folders: Folders, alerts: Alerts, timeline: Timeline, settings: Settings };

function SignIn({ onDone }) {
  const [setup, setSetup] = useState(false);
  const [error, setError] = useState("");
  useEffect(() => { api.get("/setup").then((r) => setSetup(r.needed)).catch((e) => setError(e.message)); }, []);

  async function submit(e) {
    e.preventDefault();
    try {
      const s = await api.post(setup ? "/setup" : "/login", Object.fromEntries(new FormData(e.target)));
      setSession(s);
      onDone(s);
    } catch (err) { setError(err.message); }
  }

  return (
    <main className="signin">
      <form onSubmit={submit}>
        <h1>FileSentinel</h1>
        <p>{setup ? "Create the first admin account to start monitoring." : "Sign in to review file integrity."}</p>
        <label>Username<input name="username" required minLength={3} autoComplete="username" /></label>
        <label>Password<input name="password" type="password" required minLength={8} autoComplete={setup ? "new-password" : "current-password"} /></label>
        <Problem text={error} />
        <button className="primary">{setup ? "Create account" : "Sign in"}</button>
      </form>
    </main>
  );
}

function Shell({ user, onSignOut }) {
  const read = () => (PAGES[location.hash.slice(2)] ? location.hash.slice(2) : "overview");
  const [page, setPage] = useState(read);
  useEffect(() => {
    const onChange = () => setPage(read());
    addEventListener("hashchange", onChange);
    return () => removeEventListener("hashchange", onChange);
  }, []);
  const { data: stats } = useLive(() => api.get("/stats"));
  const Page = PAGES[page];

  return (
    <div className="shell">
      <nav>
        <strong className="brand">FileSentinel</strong>
        {Object.keys(PAGES).map((p) => (
          <a key={p} href={`#/${p}`} aria-current={p === page ? "page" : undefined}>
            {p[0].toUpperCase() + p.slice(1)}
            {p === "alerts" && stats?.open_alerts > 0 && <b>{stats.open_alerts}</b>}
          </a>
        ))}
        <div className="who">
          <span>{user.username} ({user.role})</span>
          <button onClick={onSignOut}>Sign out</button>
        </div>
      </nav>
      <main className="page"><Page isAdmin={user.role === "admin"} /></main>
    </div>
  );
}

export default function App() {
  const [user, setUser] = useState(getSession);
  return user ? <Shell user={user} onSignOut={() => { setSession(null); setUser(null); }} /> : <SignIn onDone={setUser} />;
}
