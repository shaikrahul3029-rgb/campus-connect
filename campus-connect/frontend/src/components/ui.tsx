import { useEffect, useId, useState, type ButtonHTMLAttributes, type ReactNode } from "react";
import { Icon } from "./icons";

export function Button({ variant = "primary", className = "", ...p }: ButtonHTMLAttributes<HTMLButtonElement> & { variant?: "primary" | "ghost" | "danger" }) {
  const styles = { primary: "bg-sky text-night hover:brightness-95", ghost: "border border-line bg-card hover:bg-soft",
    danger: "border border-red-300 text-red-700 dark:text-red-300 hover:bg-red-500/10" };
  return <button type="button" {...p} className={`inline-flex min-h-10 items-center justify-center gap-2 rounded-xl px-4 text-sm font-semibold transition disabled:opacity-50 ${styles[variant]} ${className}`} />;
}
export const Card = ({ title, action, children, className = "" }: { title?: ReactNode; action?: ReactNode; children: ReactNode; className?: string }) => (
  <section className={`animate-rise min-w-0 rounded-2xl border border-line bg-card p-4 shadow-sm sm:p-5 ${className}`}>
    {(title || action) && <header className="mb-3 flex flex-wrap items-center justify-between gap-2"><h2 className="font-semibold">{title}</h2>{action}</header>}
    {children}
  </section>
);
export const PageTitle = ({ title, sub, action }: { title: string; sub?: string; action?: ReactNode }) => (
  <div className="mb-5 flex flex-wrap items-end justify-between gap-3">
    <div><h1 className="text-2xl font-bold tracking-tight">{title}</h1>{sub && <p className="text-sm text-muted">{sub}</p>}</div>{action}
  </div>
);
export const Empty = ({ children }: { children: ReactNode }) => <p className="py-6 text-center text-sm text-muted">{children}</p>;
export const Badge = ({ children, tone = "sky" }: { children: ReactNode; tone?: "sky" | "red" | "green" | "amber" }) => {
  const t = { sky: "bg-soft text-link", red: "bg-red-500/15 text-red-700 dark:text-red-300",
    green: "bg-green-500/15 text-green-800 dark:text-green-300", amber: "bg-amber-500/15 text-amber-800 dark:text-amber-300" };
  return <span className={`inline-block rounded-full px-2.5 py-0.5 text-xs font-semibold capitalize ${t[tone]}`}>{children}</span>;
};
export const Notice = ({ children, error }: { children: ReactNode; error?: boolean }) => !children ? null : (
  <p role={error ? "alert" : "status"} className={`my-2 rounded-xl px-3 py-2 text-sm ${error ? "bg-red-500/10 text-red-700 dark:text-red-300" : "bg-soft"}`}>{children}</p>
);
export function State({ q, children }: { q: { loading: boolean; error: string; data: any }; children: (data: any) => ReactNode }) {
  if (q.error) return <Notice error>{q.error}</Notice>;
  if (q.loading || q.data === null) return <div className="h-32 animate-pulse rounded-2xl bg-soft" aria-label="Loading" />;
  return <>{children(q.data)}</>;
}
export const Field = ({ label, children }: { label: string; children: ReactNode }) => (
  <label className="block text-sm"><span className="mb-1 block font-medium">{label}</span>{children}</label>
);
export function Password({ value, onChange, label = "Password", autoComplete = "current-password" }: { value: string; onChange: (v: string) => void; label?: string; autoComplete?: string }) {
  const [show, setShow] = useState(false);
  const id = useId();
  return <div className="text-sm"><label htmlFor={id} className="mb-1 block font-medium">{label}</label><div className="flex gap-2">
    <input id={id} type={show ? "text" : "password"} value={value} autoComplete={autoComplete} required onChange={(e) => onChange(e.target.value)} />
    <Button variant="ghost" aria-label={show ? "Hide password" : "Show password"} onClick={() => setShow(!show)}><Icon name="eye" size={18} />{show ? "Hide" : "Show"}</Button>
  </div></div>;
}
export function Modal({ title, onClose, children }: { title: string; onClose: () => void; children: ReactNode }) {
  useEffect(() => {
    const key = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    addEventListener("keydown", key);
    return () => removeEventListener("keydown", key);
  }, [onClose]);
  return <div className="fixed inset-0 z-50 flex items-end justify-center bg-black/50 sm:items-center sm:p-4">
    <div role="dialog" aria-modal="true" aria-label={title} className="animate-rise max-h-[92dvh] w-full max-w-lg overflow-y-auto rounded-t-2xl bg-card p-5 sm:rounded-2xl">
      <div className="mb-4 flex items-center justify-between"><h2 className="text-lg font-bold">{title}</h2>
        <Button variant="ghost" aria-label="Close" onClick={onClose}><Icon name="close" size={18} /></Button></div>
      {children}
    </div>
  </div>;
}
export const Bar = ({ label, value, note }: { label: string; value: number; note?: string }) => (
  <div className="mb-3">
    <div className="mb-1 flex justify-between gap-3 text-sm"><span className="truncate">{label}</span><span className="font-semibold">{note ?? `${Math.round(value)}%`}</span></div>
    <div className="h-2.5 overflow-hidden rounded-full bg-soft" role="img" aria-label={`${label}: ${Math.round(value)} percent`}>
      <div className="h-full rounded-full bg-sky" style={{ width: `${Math.min(100, value)}%` }} /></div>
  </div>
);
export function useAction() {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [ok, setOk] = useState("");
  async function run(fn: () => Promise<unknown>, success = "") {
    setBusy(true); setError(""); setOk("");
    try { await fn(); setOk(success); return true; } catch (e: any) { setError(e.message); return false; } finally { setBusy(false); }
  }
  return { busy, error, ok, run };
}
