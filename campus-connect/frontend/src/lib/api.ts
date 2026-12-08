import { useCallback, useEffect, useState } from "react";

const KEY = "cc_token";
export const getToken = () => localStorage.getItem(KEY) || sessionStorage.getItem(KEY);
export function setToken(token: string | null, remember = false) {
  localStorage.removeItem(KEY); sessionStorage.removeItem(KEY);
  if (token) (remember ? localStorage : sessionStorage).setItem(KEY, token);
}

export async function api<T = any>(path: string, method = "GET", body?: unknown): Promise<T> {
  const headers: Record<string, string> = {};
  const token = getToken();
  if (token) headers.Authorization = `Bearer ${token}`;
  const form = body instanceof FormData;
  if (body && !form) headers["Content-Type"] = "application/json";
  const res = await fetch(`/api${path}`, { method, headers, body: form ? body : body ? JSON.stringify(body) : undefined });
  const data = await res.json().catch(() => ({ error: "The server sent an unreadable response" }));
  if (!res.ok) {
    if (res.status === 401 && token) { setToken(null); location.assign("/login"); }
    throw new Error(data.error || "Request failed");
  }
  return data as T;
}

export function useApi<T = any>(path: string | null) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState("");
  const [tick, setTick] = useState(0);
  useEffect(() => {
    if (!path) return;
    let live = true;
    setError("");
    api<T>(path).then((d) => live && setData(d)).catch((e) => live && setError(e.message));
    return () => { live = false; };
  }, [path, tick]);
  const reload = useCallback(() => setTick((t) => t + 1), []);
  return { data, error, reload, loading: !!path && data === null && !error };
}

export async function uploadFile(file: File, purpose: string): Promise<{ id: number; name: string }> {
  const form = new FormData();
  form.set("purpose", purpose); form.set("file", file);
  return api("/files", "POST", form);
}

export async function fileUrl(id: number) {
  const res = await fetch(`/api/files/${id}`, { headers: { Authorization: `Bearer ${getToken()}` } });
  if (!res.ok) throw new Error("This file is not available");
  return URL.createObjectURL(await res.blob());
}

export async function openFile(id: number, name?: string) {
  const tab = name ? null : window.open("", "_blank");
  try {
    const url = await fileUrl(id);
    if (tab) { tab.location.href = url; return; }
    const a = document.createElement("a");
    a.href = url; a.download = name || "file"; a.click();
    setTimeout(() => URL.revokeObjectURL(url), 10000);
  } catch (e: any) { tab?.close(); alert(e.message); }
}

export const when = (iso?: string | null) => iso ? new Date(iso).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" }) : "";
export const day = (d: string) => new Date(d + "T00:00:00").toLocaleDateString(undefined, { weekday: "short", day: "numeric", month: "short" });
export const DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];
