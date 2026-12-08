import { useEffect, useState } from "react";
import { api, uploadFile, useApi, when } from "../lib/api";
import { Badge, Button, Card, Field, Notice, PageTitle, Password, State, useAction } from "../components/ui";

export function Profile({ me }: { me: any }) {
  const rows = [["Name", me.full_name], ["Email", me.email], ["Phone", me.phone], ["Role", me.role], ["ID", me.person_code],
    ["Institution", me.institution.name], ["Branch", me.branch], ["Year", me.year], ["Semester", me.semester]];
  return <>
    <PageTitle title="Profile" sub="Edit these in Settings" />
    <Card><dl className="grid gap-4 sm:grid-cols-2">{rows.map(([k, v]) => v ? <div key={k}><dt className="text-sm text-muted">{k}</dt><dd className="font-medium break-words">{v}</dd></div> : null)}</dl></Card>
  </>;
}

export function Settings({ me, refresh, logout }: { me: any; refresh: () => void; logout: () => void }) {
  const [f, set] = useState({ full_name: me.full_name, phone: me.phone, theme: me.theme, preferences: me.preferences, avatar_file_id: me.avatar_file_id });
  const [pw, setPw] = useState({ current_password: "", password: "", confirm_password: "" });
  useEffect(() => set((x) => ({ ...x, avatar_file_id: me.avatar_file_id })), [me.avatar_file_id]);
  const sessions = useApi("/settings/sessions");
  const a = useAction(), b = useAction();
  const save = (next = f) => { set(next); return a.run(async () => { await api("/settings", "PUT", next); refresh(); }, "Saved"); };
  const prefs = [["enabled", "All notifications"], ["announcements", "Announcements"], ["assignments", "Assignment reminders"], ["exams", "Examination reminders"], ["timetable", "Timetable updates"]];
  return <>
    <PageTitle title="Settings" />
    <Notice>{a.ok}</Notice><Notice error>{a.error}</Notice>
    <div className="grid gap-4 lg:grid-cols-2">
      <Card title="General">
        <form className="space-y-3" onSubmit={(e) => { e.preventDefault(); save(); }}>
          <Field label="Full name"><input value={f.full_name} onChange={(e) => set({ ...f, full_name: e.target.value })} /></Field>
          <Field label="Phone"><input value={f.phone} onChange={(e) => set({ ...f, phone: e.target.value })} /></Field>
          <Field label="Profile picture"><input type="file" accept="image/png,image/jpeg,image/webp" onChange={(e) => {
            const file = e.target.files?.[0];
            if (file) a.run(async () => { const u = await uploadFile(file, "avatar"); const next = { ...f, avatar_file_id: u.id }; set(next); await api("/settings", "PUT", next); refresh(); }, "Picture updated");
          }} /></Field>
          <p className="text-sm text-muted">Email: {me.email}</p>
          <Button type="submit" disabled={a.busy}>Save profile</Button>
        </form>
      </Card>
      <Card title="Appearance"><div className="flex flex-wrap gap-2">{["light", "dark", "system"].map((t) =>
        <Button key={t} variant={f.theme === t ? "primary" : "ghost"} onClick={() => save({ ...f, theme: t })}>{t === "system" ? "System default" : `${t[0].toUpperCase()}${t.slice(1)} theme`}</Button>)}</div></Card>
      <Card title="Notifications"><div className="space-y-3">{prefs.map(([k, label]) => <label key={k} className="flex items-center justify-between gap-3 text-sm">{label}
        <input type="checkbox" className="size-5" checked={f.preferences[k]} onChange={(e) => save({ ...f, preferences: { ...f.preferences, [k]: e.target.checked } })} /></label>)}
        <p className="text-xs text-muted">Emergency and urgent notices are always delivered.</p></div></Card>
      <Card title="Change password">
        <form className="space-y-3" onSubmit={(e) => { e.preventDefault(); b.run(async () => { await api("/settings/password", "POST", pw); setPw({ current_password: "", password: "", confirm_password: "" }); sessions.reload(); }, "Password changed. Other devices were signed out."); }}>
          <Password label="Current password" value={pw.current_password} onChange={(current_password) => setPw({ ...pw, current_password })} />
          <Password label="New password" autoComplete="new-password" value={pw.password} onChange={(password) => setPw({ ...pw, password })} />
          <Password label="Confirm new password" autoComplete="new-password" value={pw.confirm_password} onChange={(confirm_password) => setPw({ ...pw, confirm_password })} />
          <Notice>{b.ok}</Notice><Notice error>{b.error}</Notice>
          <Button type="submit" disabled={b.busy}>Update password</Button>
        </form>
      </Card>
      <Card title="Active sessions" className="lg:col-span-2">
        <State q={sessions}>{(list) => <ul className="divide-y divide-line">{list.map((s: any) => <li key={s.id} className="flex items-center justify-between gap-3 py-2">
          <div className="min-w-0"><p className="truncate text-sm">{s.user_agent || "Unknown device"}</p><p className="text-xs text-muted">{s.ip} · {when(s.created_at)}</p></div>
          {s.current ? <Badge tone="green">This device</Badge> : <Button variant="danger" onClick={() => api(`/settings/sessions/${s.id}`, "DELETE").then(sessions.reload)}>Sign out</Button>}
        </li>)}</ul>}</State>
        <Button variant="danger" className="mt-3" onClick={logout}>Log out</Button>
      </Card>
    </div>
  </>;
}
