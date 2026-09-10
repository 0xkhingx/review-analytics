export const API = process.env.NEXT_PUBLIC_API || "http://localhost:8001";
export const KEY = process.env.NEXT_PUBLIC_API_KEY || "dev-key-change-me";
export const headers = { "X-API-Key": KEY };
export async function api(path: string, opts: RequestInit = {}) {
  const r = await fetch(`${API}${path}`, { ...opts, headers: { ...(opts.headers || {}), ...headers } });
  if (!r.ok) throw new Error(`${r.status} ${await r.text()}`);
  return r.json();
}
