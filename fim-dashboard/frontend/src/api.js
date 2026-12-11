export const getSession = () => {
  try { return JSON.parse(sessionStorage.getItem("fim")); } catch { return null; }
};
export const setSession = (s) =>
  s ? sessionStorage.setItem("fim", JSON.stringify(s)) : sessionStorage.removeItem("fim");

async function request(path, { method = "GET", body, form } = {}) {
  const headers = {};
  const session = getSession();
  if (session) headers.Authorization = `Bearer ${session.token}`;
  if (body) headers["Content-Type"] = "application/json";
  const res = await fetch(`/api${path}`, { method, headers, body: form || (body && JSON.stringify(body)) });
  if (res.status === 401 && session) {
    setSession(null);
    location.reload();
  }
  if (!res.ok) {
    const data = await res.json().catch(() => ({}));
    const detail = Array.isArray(data.detail)
      ? data.detail.map((d) => `${d.loc.at(-1)}: ${d.msg}`).join(". ")
      : data.detail;
    throw new Error(detail || `Request failed (${res.status}). Check that the server is running.`);
  }
  if (res.status === 204) return null;
  return res.headers.get("content-type")?.includes("text/csv") ? res.blob() : res.json();
}

export const api = {
  get: (p) => request(p),
  post: (p, body) => request(p, { method: "POST", body }),
  put: (p, body) => request(p, { method: "PUT", body }),
  patch: (p, body) => request(p, { method: "PATCH", body }),
  del: (p) => request(p, { method: "DELETE" }),
  upload: (p, form) => request(p, { method: "POST", form }),
};

export async function download(path, filename) {
  const url = URL.createObjectURL(await request(path));
  Object.assign(document.createElement("a"), { href: url, download: filename }).click();
  URL.revokeObjectURL(url);
}
