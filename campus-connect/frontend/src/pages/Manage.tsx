import { useEffect, useState } from "react";
import { api, openFile, uploadFile, useApi, when } from "../lib/api";
import { Badge, Button, Card, Empty, Field, Modal, Notice, PageTitle, State, useAction } from "../components/ui";
import { payload, ResourceManager } from "../components/ResourceManager";
import { CampusMap } from "./Campus";

// [path, title, icon, permission or "admin"]
export const SECTIONS: [string, string, string, string?][] = [
  ["", "Overview", "home"], ["profile", "College Profile", "user", "admin"], ["departments", "Departments", "grid", "academics"],
  ["branches", "Branches & Sections", "grid", "academics"], ["rooms", "Rooms", "map", "rooms"], ["map", "Campus Map", "map", "map"],
  ["timetables", "Timetables", "clock", "timetable"], ["exams", "Examinations", "exam", "exams"], ["syllabus", "Syllabus", "book", "syllabus"],
  ["assignments", "Assignments", "tasks", "assignments"], ["members", "Students & Staff", "user", "students"], ["attendance", "Attendance", "check", "students"],
  ["results", "Marks & Results", "chart", "results"], ["announcements", "Announcements", "mega", "announcements"], ["events", "Events", "calendar", "events"],
  ["notifications", "Send Notification", "bell", "announcements"], ["coding", "Coding Problems", "code", "coding"],
  ["modules", "Optional Modules", "grid", "modules_content"], ["logs", "Activity Log", "clock", "admin"],
];

function Overview({ me }: { me: any }) {
  const q = useApi("/faculty/overview");
  return <State q={q}>{(d) => <>
    <div className="mb-4 grid grid-cols-2 gap-3 lg:grid-cols-3">{Object.entries(d.counts).map(([k, v]) =>
      <Card key={k}><p className="text-2xl font-bold">{v as number}</p><p className="text-sm text-muted capitalize">{k.replaceAll("_", " ")}</p></Card>)}</div>
    {d.codes && <Card title="Invite people">
      {[["Portal link", `${location.origin}/college/${me.institution.slug}`], ["Student code", d.codes.student_code], ["Faculty code", d.codes.faculty_code]].map(([k, v]) =>
        <p key={k} className="mb-2 flex flex-wrap items-center gap-2 text-sm"><span className="w-28 text-muted">{k}</span><code className="font-semibold break-all">{v}</code>
          <Button variant="ghost" onClick={() => navigator.clipboard?.writeText(v)}>Copy</Button></p>)}
      <p className="text-xs text-muted">Students using the code join immediately. Faculty, and anyone joining with only the link, wait for approval under Students & Staff.</p></Card>}
  </>}</State>;
}

function CollegeProfile({ me, refresh }: { me: any; refresh: () => void }) {
  const keys = ["name", "institution_type", "address", "description", "contact_email", "contact_phone", "academic_year", "timezone"];
  const [f, set] = useState<any>(() => Object.fromEntries([...keys, "logo_file_id"].map((k) => [k, me.institution[k]])));
  const a = useAction();
  return <Card>
    <form className="space-y-3" onSubmit={(e) => { e.preventDefault(); a.run(async () => { await api(`/institutions/${me.institution.id}`, "PUT", f); refresh(); }, "Saved"); }}>
      {keys.map((k) => <Field key={k} label={k.replaceAll("_", " ").replace(/^./, (c) => c.toUpperCase())}>
        {k === "institution_type" ? <select value={f[k]} onChange={(e) => set({ ...f, [k]: e.target.value })}>{["school", "college", "university", "institute"].map((t) => <option key={t}>{t}</option>)}</select>
          : <input value={f[k] ?? ""} onChange={(e) => set({ ...f, [k]: e.target.value })} />}</Field>)}
      <Field label="Logo"><input type="file" accept="image/png,image/jpeg,image/webp" onChange={(e) => {
        const file = e.target.files?.[0];
        if (file) a.run(async () => { const u = await uploadFile(file, "logo"); set((x: any) => ({ ...x, logo_file_id: u.id })); }, "Logo uploaded. Press Save to apply.");
      }} /></Field>
      <Notice>{a.ok}</Notice><Notice error>{a.error}</Notice>
      <Button type="submit" disabled={a.busy}>Save changes</Button>
    </form>
  </Card>;
}

function MapManager({ meta }: { meta: any }) {
  const [version, setVersion] = useState(0);
  const map = useApi(`/campus/map?_=${version}`);
  const rooms = useApi(meta.resources.rooms.can_manage ? `/faculty/rooms?page_size=500&_=${version}` : null);
  const [room, setRoom] = useState("");
  const a = useAction();
  const place = (x: number, y: number) => {
    const row = rooms.data?.items.find((r: any) => r.id === Number(room));
    if (!row) return;
    a.run(async () => { await api(`/faculty/rooms/${row.id}`, "PUT", payload(meta.resources.rooms.fields, { ...row, map_x: x, map_y: y })); setVersion((v) => v + 1); }, "Marker placed");
  };
  return <>
    <ResourceManager name="campus-maps" meta={meta} extra={() => <Button variant="ghost" onClick={() => setVersion((v) => v + 1)}>Show newest</Button>} />
    {map.data?.map && rooms.data && <Card title="Place room markers">
      <select aria-label="Room to place" className="mb-3" value={room} onChange={(e) => setRoom(e.target.value)}>
        <option value="">Choose a room, then click on the map</option>{rooms.data.items.map((r: any) => <option key={r.id} value={r.id}>{r._label}</option>)}</select>
      <Notice>{a.ok}</Notice><Notice error>{a.error}</Notice>
      <CampusMap fileId={map.data.map.file_id} pins={map.data.pins} onPlace={place} />
    </Card>}
  </>;
}

function Members({ me }: { me: any }) {
  const [q, setQ] = useState("");
  const [page, setPage] = useState(1);
  const list = useApi(`/faculty/members?page=${page}&q=${encodeURIComponent(q)}`);
  const [edit, setEdit] = useState<any>(null);
  const [lookups, setLookups] = useState<any>({ branches: [], sections: [], permissions: [] });
  const a = useAction();
  useEffect(() => {
    Promise.all([api("/faculty/lookup/branches"), api("/faculty/lookup/sections"), api("/faculty/meta")])
      .then(([branches, sections, m]) => setLookups({ branches, sections, permissions: m.permissions }));
  }, []);
  const admin = me.role === "admin";
  const save = () => a.run(async () => {
    const keys = ["status", "role", "permissions", "branch_id", "section_id", "year", "semester"];
    await api(`/faculty/members/${edit.id}`, "PUT", Object.fromEntries(keys.map((k) => [k, edit[k]])));
    setEdit(null); list.reload();
  });
  const num = (k: string) => <input type="number" min={1} max={12} value={edit[k] ?? ""} onChange={(e) => setEdit({ ...edit, [k]: Number(e.target.value) || null })} />;
  const pick = (k: string, options: any[]) => <select value={edit[k] ?? ""} onChange={(e) => setEdit({ ...edit, [k]: Number(e.target.value) || null })}>
    <option value="">None</option>{options.map((o) => <option key={o.id} value={o.id}>{o.label}</option>)}</select>;
  return <Card>
    <input type="search" aria-label="Search people" placeholder="Search name, ID or email" className="mb-3" value={q} onChange={(e) => { setQ(e.target.value); setPage(1); }} />
    <State q={list}>{(d) => <><ul className="divide-y divide-line">{d.items.map((m: any) => <li key={m.id} className="flex flex-wrap items-center justify-between gap-2 py-3">
      <div className="min-w-0"><p className="font-medium">{m.full_name} <Badge>{m.role}</Badge> {m.status !== "active" && <Badge tone={m.status === "pending" ? "amber" : "red"}>{m.status}</Badge>}</p>
        <p className="text-sm text-muted break-all">{m.person_code} · {m.email}{m.branch && ` · ${m.branch} sem ${m.semester}${m.section ? `, ${m.section}` : ""}`}</p></div>
      <Button variant="ghost" onClick={() => setEdit(m)}>{m.status === "pending" ? "Review" : "Manage"}</Button></li>)}</ul>
      {d.total > d.page_size && <div className="mt-3 flex justify-end gap-2"><Button variant="ghost" disabled={page === 1} onClick={() => setPage(page - 1)}>Previous</Button>
        <Button variant="ghost" disabled={page * d.page_size >= d.total} onClick={() => setPage(page + 1)}>Next</Button></div>}</>}</State>
    {edit && <Modal title={edit.full_name} onClose={() => setEdit(null)}><div className="space-y-3">
      <Field label="Account status"><select value={edit.status} onChange={(e) => setEdit({ ...edit, status: e.target.value })}><option value="active">Active (approved)</option><option value="pending">Pending</option><option value="disabled">Disabled</option></select></Field>
      {admin && <Field label="Role"><select value={edit.role} onChange={(e) => setEdit({ ...edit, role: e.target.value })}><option>student</option><option>faculty</option><option>admin</option></select></Field>}
      {edit.role === "student" && <><Field label="Branch">{pick("branch_id", lookups.branches)}</Field><Field label="Section">{pick("section_id", lookups.sections)}</Field>
        <div className="grid grid-cols-2 gap-3"><Field label="Year">{num("year")}</Field><Field label="Semester">{num("semester")}</Field></div></>}
      {admin && edit.role === "faculty" && <fieldset><legend className="mb-2 text-sm font-medium">Permissions</legend><div className="grid grid-cols-2 gap-2">{lookups.permissions.map((p: string) =>
        <label key={p} className="flex items-center gap-2 text-sm capitalize"><input type="checkbox" checked={edit.permissions.includes(p)}
          onChange={(e) => setEdit({ ...edit, permissions: e.target.checked ? [...edit.permissions, p] : edit.permissions.filter((x: string) => x !== p) })} />{p.replaceAll("_", " ")}</label>)}</div></fieldset>}
      <Notice error>{a.error}</Notice>
      <Button className="w-full" disabled={a.busy} onClick={save}>Save</Button>
    </div></Modal>}
  </Card>;
}

function AttendanceSheet() {
  const subjects = useApi("/faculty/lookup/subjects");
  const [subject, setSubject] = useState("");
  const [date, setDate] = useState(() => new Date().toLocaleDateString("en-CA"));
  const sheet = useApi(subject ? `/faculty/attendance-sheet?subject_id=${subject}&date=${date}` : null);
  const [marks, setMarks] = useState<Record<number, boolean>>({});
  useEffect(() => { setMarks(Object.fromEntries((sheet.data || []).map((r: any) => [r.student_member_id, r.present ?? true]))); }, [sheet.data]);
  const a = useAction();
  return <Card>
    <div className="mb-3 grid gap-3 sm:grid-cols-2">
      <select aria-label="Subject" value={subject} onChange={(e) => setSubject(e.target.value)}><option value="">Choose a subject</option>
        {subjects.data?.map((s: any) => <option key={s.id} value={s.id}>{s.label}</option>)}</select>
      <input aria-label="Class date" type="date" value={date} onChange={(e) => setDate(e.target.value)} />
    </div>
    {subject && <State q={sheet}>{(rows) => rows.length ? <>
      <ul className="divide-y divide-line">{rows.map((r: any) => <li key={r.student_member_id}><label className="flex items-center justify-between py-2 text-sm">{r.person_code} · {r.full_name}
        <span className="flex items-center gap-2">Present<input type="checkbox" className="size-5" checked={marks[r.student_member_id] ?? true} onChange={(e) => setMarks({ ...marks, [r.student_member_id]: e.target.checked })} /></span></label></li>)}</ul>
      <Notice>{a.ok}</Notice><Notice error>{a.error}</Notice>
      <Button className="mt-3" disabled={a.busy} onClick={() => a.run(() => api("/faculty/attendance", "POST", { subject_id: Number(subject), class_date: date,
        marks: rows.map((r: any) => ({ student_member_id: r.student_member_id, present: marks[r.student_member_id] ?? true })) }), "Attendance saved")}>Save attendance</Button>
    </> : <Empty>No students in this subject's branch and semester.</Empty>}</State>}
  </Card>;
}

function Submissions({ assignment, onClose }: { assignment: any; onClose: () => void }) {
  const q = useApi(`/faculty/assignments/${assignment.id}/submissions`);
  const [grades, setGrades] = useState<Record<number, { marks?: string; feedback?: string }>>({});
  const a = useAction();
  return <Modal title={`Submissions · ${assignment.title}`} onClose={onClose}>
    <Notice>{a.ok}</Notice><Notice error>{a.error}</Notice>
    <State q={q}>{(rows) => rows.length ? <ul className="space-y-4">{rows.map((s: any) => {
      const g = { marks: s.marks ?? "", feedback: s.feedback ?? "", ...grades[s.id] };
      return <li key={s.id} className="rounded-xl border border-line p-3">
        <p className="font-medium">{s.full_name} · {s.person_code} {s.late && <Badge tone="red">Late</Badge>}</p>
        <p className="mb-2 text-xs text-muted">{when(s.submitted_at)}</p>
        {s.note && <p className="mb-2 text-sm whitespace-pre-wrap">{s.note}</p>}
        {s.file_id && <Button variant="ghost" className="mb-2" onClick={() => openFile(s.file_id, s.file_name)}>Download {s.file_name}</Button>}
        <div className="grid grid-cols-[7rem_1fr] gap-2">
          <input aria-label="Marks" type="number" step="any" placeholder={`/ ${s.max_marks}`} value={g.marks} onChange={(e) => setGrades({ ...grades, [s.id]: { ...g, marks: e.target.value } })} />
          <input aria-label="Feedback" placeholder="Feedback" value={g.feedback} onChange={(e) => setGrades({ ...grades, [s.id]: { ...g, feedback: e.target.value } })} /></div>
        <Button className="mt-2" disabled={g.marks === ""} onClick={() => a.run(async () => { await api(`/faculty/submissions/${s.id}`, "PUT", { marks: Number(g.marks), feedback: g.feedback }); q.reload(); }, `Saved marks for ${s.full_name}`)}>Save marks</Button>
      </li>;
    })}</ul> : <Empty>No submissions yet.</Empty>}</State>
  </Modal>;
}

function Broadcast() {
  const [f, set] = useState({ title: "", body: "", semester: "" });
  const a = useAction();
  return <Card><form className="space-y-3" onSubmit={(e) => { e.preventDefault(); a.run(async () => {
    await api("/faculty/notifications", "POST", { ...f, semester: f.semester ? Number(f.semester) : null }); set({ title: "", body: "", semester: "" }); }, "Notification sent"); }}>
    <Field label="Title"><input required value={f.title} onChange={(e) => set({ ...f, title: e.target.value })} /></Field>
    <Field label="Message"><textarea maxLength={300} value={f.body} onChange={(e) => set({ ...f, body: e.target.value })} /></Field>
    <Field label="Semester (blank = all students)"><input type="number" min={1} max={12} value={f.semester} onChange={(e) => set({ ...f, semester: e.target.value })} /></Field>
    <Notice>{a.ok}</Notice><Notice error>{a.error}</Notice><Button type="submit" disabled={a.busy}>Send to students</Button>
  </form></Card>;
}

function Modules({ me, meta, refresh }: { me: any; meta: any; refresh: () => void }) {
  const q = useApi("/modules");
  const a = useAction();
  return <>
    <Card title="Student menu modules" className="mb-4">
      <Notice error>{a.error}</Notice>
      <State q={q}>{(list) => <ul className="divide-y divide-line">{list.map((m: any) => <li key={m.key}><label className="flex items-center justify-between py-2 text-sm">{m.name}
        <input type="checkbox" className="size-5" disabled={me.role !== "admin"} checked={m.enabled}
          onChange={(e) => a.run(async () => { await api(`/modules/${m.key}`, "PUT", { enabled: e.target.checked }); q.reload(); refresh(); })} /></label></li>)}</ul>}</State>
      {me.role !== "admin" && <p className="mt-2 text-xs text-muted">Only an administrator can turn modules on or off.</p>}
    </Card>
    <ResourceManager name="module-items" meta={meta} />
  </>;
}

function Logs() {
  const [page, setPage] = useState(1);
  const q = useApi(`/faculty/logs?page=${page}`);
  return <Card><State q={q}>{(d) => <>
    <ul className="divide-y divide-line">{d.items.map((l: any) => <li key={l.id} className="py-2 text-sm">
      <p><b>{l.full_name || "System"}</b> · {l.action} {l.entity.replaceAll("_", " ")}</p><p className="truncate text-muted">{when(l.created_at)} · {l.summary}</p></li>)}</ul>
    <div className="mt-3 flex justify-end gap-2"><Button variant="ghost" disabled={page === 1} onClick={() => setPage(page - 1)}>Newer</Button>
      <Button variant="ghost" disabled={page * d.page_size >= d.total} onClick={() => setPage(page + 1)}>Older</Button></div></>}</State></Card>;
}

function TimetableManager({ meta }: { meta: any }) {
  const [current, setCurrent] = useState<any>(null);
  return <>
    <ResourceManager name="timetables" meta={meta} extra={(row) => <Button onClick={() => setCurrent(row)}>Edit slots</Button>} />
    {current ? <><p className="mb-2 font-semibold">Slots for {current.title}</p><ResourceManager key={current.id} name="timetable-entries" meta={meta} fixed={{ timetable_id: current.id }} /></>
      : <p className="text-sm text-muted">Choose "Edit slots" to add classes and breaks. Students see a timetable once it is published; later slot changes appear immediately.</p>}
  </>;
}

export function Manage({ section, me, refresh }: { section: string; me: any; refresh: () => void }) {
  const meta = useApi("/faculty/meta");
  const [grading, setGrading] = useState<any>(null);
  const entry = SECTIONS.find((s) => s[0] === section);
  if (!entry) return <Card><Empty>Page not found.</Empty></Card>;
  return <>
    <PageTitle title={entry[1]} sub={me.institution.name} />
    <State q={meta}>{(m) => {
      const R = (name: string, extra?: (row: any) => any) => <ResourceManager key={name} name={name} meta={m} extra={extra} />;
      switch (section) {
        case "": return <Overview me={me} />;
        case "profile": return <CollegeProfile me={me} refresh={refresh} />;
        case "departments": return <>{R("departments")}{R("subjects")}</>;
        case "branches": return <>{R("branches")}{R("sections")}</>;
        case "rooms": return R("rooms");
        case "map": return <MapManager meta={m} />;
        case "timetables": return <TimetableManager meta={m} />;
        case "exams": return <>{R("examinations")}{R("exam-subjects")}</>;
        case "syllabus": return <>{R("syllabus")}{R("study-materials")}</>;
        case "assignments": return <>{R("assignments", (row) => <Button onClick={() => setGrading(row)}>Submissions</Button>)}
          {grading && <Submissions assignment={grading} onClose={() => setGrading(null)} />}</>;
        case "members": return <Members me={me} />;
        case "attendance": return <AttendanceSheet />;
        case "results": return R("results");
        case "announcements": return R("announcements");
        case "events": return R("events");
        case "notifications": return <Broadcast />;
        case "coding": return R("coding-problems");
        case "modules": return <Modules me={me} meta={m} refresh={refresh} />;
        case "logs": return <Logs />;
        default: return null;
      }
    }}</State>
  </>;
}
