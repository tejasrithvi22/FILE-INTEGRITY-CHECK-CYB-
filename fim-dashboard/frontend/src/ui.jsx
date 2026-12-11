import { useCallback, useEffect, useState } from "react";

/** Fetch data and refresh it every few seconds so new alerts appear without reloading. */
export function useLive(loader, deps = [], every = 5000) {
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const reload = useCallback(
    () => loader().then((d) => { setData(d); setError(""); }).catch((e) => setError(e.message)),
    deps // eslint-disable-line
  );
  useEffect(() => {
    reload();
    const timer = setInterval(reload, every);
    return () => clearInterval(timer);
  }, [reload, every]);
  return { data, error, reload };
}

export const when = (iso) =>
  iso ? new Date(iso).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" }) : "Never";

export const size = (b) =>
  b < 1024 ? `${b} B` : b < 1048576 ? `${(b / 1024).toFixed(1)} KB` : `${(b / 1048576).toFixed(1)} MB`;

const LABELS = { intact: "Intact", modified: "Modified", missing: "Missing", new: "New", unreadable: "Unreadable" };
export const Status = ({ value }) => <span className={`badge ${value}`}>{LABELS[value] || value}</span>;

/** A SHA-256 shown in 8-character blocks; blocks that differ from `against` are highlighted. */
export function Hash({ value, against }) {
  if (!value) return <span className="muted">No hash (file cannot be read)</span>;
  return (
    <code className="hash">
      {value.match(/.{8}/g).map((block, i) => (
        <span key={i} className={against && against.slice(i * 8, i * 8 + 8) !== block ? "differs" : ""}>
          {block}
        </span>
      ))}
    </code>
  );
}

export const Empty = ({ children }) => <p className="empty">{children}</p>;
export const Problem = ({ text }) => (text ? <p className="problem" role="alert">{text}</p> : null);

export function EventList({ events }) {
  if (!events.length) return <Empty>Nothing has happened yet. Upload a file to start the record.</Empty>;
  return (
    <ol className="timeline">
      {events.map((e) => (
        <li key={e.id} className={e.type}>
          <time>{when(e.ts)}</time>
          <div>
            <p>{e.file_name && !e.detail.includes(e.file_name) ? `${e.file_name}: ` : ""}{e.detail}</p>
            <small>{e.actor === "scheduler" ? "Automatic scan" : e.actor} <code title={e.hash}>#{e.hash.slice(0, 10)}</code></small>
          </div>
        </li>
      ))}
    </ol>
  );
}
