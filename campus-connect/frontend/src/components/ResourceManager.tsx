// Generic list / add / edit / delete screen, built from the field definitions the API publishes.
import { useEffect, useState } from "react";
import { api, uploadFile, useApi, when } from "../lib/api";
import { Badge, Button, Card, Empty, Field, Modal, Notice, State, useAction } from "./ui";

const pad = (n: number) => String(n).padStart(2, "0");
const toLocal = (iso: string) => { const d = new Date(iso); return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`; };
export const payload = (fields: any[], row: any) => Object.fromEntries(fields.map((f) => [f.name, row[f.name] ?? null]));

function useLookups(fields: any[], tick: number) {
  const [map, setMap] = useState<Record<string, any[]>>({});
  useEffect(() => {
    const targets = [...new Set(fields.filter((f) => f.kind === "ref").map((f) => f.target))] as string[];
    Promise.all(targets.map((t) => api(`/faculty/lookup/${t}`).then((r) => [t, r] as const))).then((r) => setMap(Object.fromEntries(r))).catch(() => {});
  }, [fields, tick]);
  return map;
}

function Input({ f, value, set, lookups, setBusy }: any) {
  const [name, setName] = useState("");
  const [error, setError] = useState("");
  const common = { required: f.required, value: value ?? "", "aria-label": f.label };
  if (f.kind === "bool") return <input type="checkbox" className="size-5" checked={!!value} onChange={(e) => set(e.target.checked)} />;
  if (f.kind === "text") return <textarea rows={3} {...common} onChange={(e) => set(e.target.value || null)} />;
  if (f.kind === "ref") return <select {...common} onChange={(e) => set(Number(e.target.value) || null)}><option value="">Select...</option>
    {(lookups[f.target] || []).map((o: any) => <option key={o.id} value={o.id}>{o.label}</option>)}</select>;
  if (f.kind === "enum") return <select {...common} onChange={(e) => set(e.target.value === "" ? null : typeof f.options[0] === "number" ? Number(e.target.value) : e.target.value)}>
    <option value="">Select...</option>{f.options.map((o: any, i: number) => <option key={o} value={o}>{f.names?.[i] ?? o}</option>)}</select>;
  if (f.kind === "file") return <><input type="file" accept={f.accept} required={f.required && !value} onChange={async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setBusy(true); setError("");
    try { const u = await uploadFile(file, f.purpose); set(u.id); setName(u.name); } catch (x: any) { setError(x.message); } finally { setBusy(false); }
  }} />{name ? <span className="text-xs">Uploaded {name}</span> : value ? <span className="text-xs">A file is attached.</span> : null}<Notice error>{error}</Notice></>;
  if (f.kind === "datetime") return <input type="datetime-local" required={f.required} value={value ? toLocal(value) : ""} onChange={(e) => set(e.target.value ? new Date(e.target.value).toISOString() : null)} />;
  const type = ({ int: "number", num: "number", date: "date", time: "time" } as any)[f.kind] || "text";
  return <input type={type} step={f.kind === "num" ? "any" : undefined} min={f.min} max={f.max} {...common}
    onChange={(e) => set(e.target.value === "" ? null : type === "number" ? Number(e.target.value) : e.target.value)} />;
}

function show(f: any, value: any, lookups: any) {
  if (value === null || value === undefined || value === "") return "";
  if (f.kind === "ref") return lookups[f.target]?.find((o: any) => o.id === value)?.label ?? "";
  if (f.kind === "enum") return f.names?.[f.options.indexOf(value)] ?? value;
  if (f.kind === "datetime") return when(value);
  return String(value);
}

export function ResourceManager({ name, meta, fixed = {}, extra, tick = 0 }: { name: string; meta: any; fixed?: Record<string, any>; extra?: (row: any) => any; tick?: number }) {
  const res = meta.resources[name];
  const [q, setQ] = useState("");
  const [page, setPage] = useState(1);
  const [editing, setEditing] = useState<any>(null);
  const [uploading, setUploading] = useState(false);
  const [version, setVersion] = useState(0);
  const fixedQuery = Object.entries(fixed).map(([k, v]) => `&${k}=${v}`).join("");
  const list = useApi(res.can_manage ? `/faculty/${name}?page=${page}&q=${encodeURIComponent(q)}${fixedQuery}&_=${version + tick}` : null);
  const lookups = useLookups(res.fields, version + tick);
  const a = useAction();
  const changed = () => setVersion((v) => v + 1);
  const blank = () => ({ ...Object.fromEntries(res.fields.map((f: any) => [f.name, f.default ?? (f.kind === "bool" ? false : null)])), ...fixed });
  const save = async () => {
    const ok = await a.run(() => api(`/faculty/${name}${editing.id ? `/${editing.id}` : ""}`, editing.id ? "PUT" : "POST", payload(res.fields, editing)));
    if (ok) { setEditing(null); changed(); }
  };
  const remove = async (row: any) => {
    if (confirm(`Delete "${row._label}"? Linked records may also be deleted.`)) { await a.run(() => api(`/faculty/${name}/${row.id}`, "DELETE")); changed(); }
  };
  const publish = async (row: any) => { await a.run(() => api(`/faculty/${name}/${row.id}`, "PUT", payload(res.fields, { ...row, published: !row.published }))); changed(); };

  if (!res.can_manage) return <Card><Empty>You do not have permission to manage {res.title.toLowerCase()}. Ask your administrator.</Empty></Card>;
  const columns = res.fields.filter((f: any) => !["text", "file", "bool"].includes(f.kind) && !(f.name in fixed)).slice(0, 6);
  return <Card title={res.title} action={<Button onClick={() => setEditing(blank())}>Add new</Button>} className="mb-4">
    <input type="search" aria-label={`Search ${res.title}`} placeholder="Search..." value={q} onChange={(e) => { setQ(e.target.value); setPage(1); }} className="mb-3" />
    <Notice error>{!editing && a.error}</Notice>
    <State q={list}>{(d) => d.items.length === 0 ? <Empty>Nothing here yet.</Empty> : <>
      <ul className="divide-y divide-line">{d.items.map((row: any) => <li key={row.id} className="flex flex-wrap items-center justify-between gap-2 py-3">
        <div className="min-w-0 flex-1 basis-60">
          <p className="font-medium break-words">{show(columns[0], row[columns[0].name], lookups) || row._label}
            {"published" in row && <span className="ml-2"><Badge tone={row.published ? "green" : "amber"}>{row.published ? "Published" : "Draft"}</Badge></span>}</p>
          <p className="text-sm text-muted break-words">{columns.slice(1).map((f: any) => show(f, row[f.name], lookups)).filter(Boolean).join(" · ")}</p>
        </div>
        <div className="flex flex-wrap gap-2">{extra?.(row)}
          {"published" in row && <Button variant="ghost" onClick={() => publish(row)}>{row.published ? "Unpublish" : "Publish"}</Button>}
          <Button variant="ghost" onClick={() => setEditing(row)}>Edit</Button>
          <Button variant="danger" onClick={() => remove(row)}>Delete</Button></div>
      </li>)}</ul>
      <div className="mt-3 flex items-center justify-between text-sm"><span className="text-muted">{d.total} total</span>
        {d.total > d.page_size && <span className="flex gap-2"><Button variant="ghost" disabled={page === 1} onClick={() => setPage(page - 1)}>Previous</Button>
          <Button variant="ghost" disabled={page * d.page_size >= d.total} onClick={() => setPage(page + 1)}>Next</Button></span>}</div>
    </>}</State>
    {editing && <Modal title={`${editing.id ? "Edit" : "Add"} · ${res.title}`} onClose={() => setEditing(null)}>
      <form className="space-y-3" onSubmit={(e) => { e.preventDefault(); save(); }}>
        {res.fields.filter((f: any) => !(f.name in fixed)).map((f: any) => <Field key={f.name} label={f.label + (f.required ? " *" : "")}>
          <Input f={f} value={editing[f.name]} lookups={lookups} setBusy={setUploading} set={(v: any) => setEditing((x: any) => ({ ...x, [f.name]: v }))} /></Field>)}
        <Notice error>{a.error}</Notice>
        <Button type="submit" className="w-full" disabled={a.busy || uploading}>{uploading ? "Uploading..." : "Save"}</Button>
      </form>
    </Modal>}
  </Card>;
}
