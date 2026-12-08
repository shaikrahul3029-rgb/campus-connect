import { useState } from "react";
import { api, day, DAYS, openFile, uploadFile, useApi, when } from "../lib/api";
import { Badge, Bar, Button, Card, Empty, Field, Modal, Notice, PageTitle, State, useAction } from "../components/ui";

export const Slots = ({ entries }: { entries: any[] }) => (
  <ul className="space-y-2">{entries.map((e, i) => <li key={i} className={`flex gap-3 rounded-xl p-3 ${e.is_break ? "border border-dashed border-line" : "bg-soft"}`}>
    <p className="w-14 shrink-0 text-sm font-semibold">{e.start_time}<br /><span className="font-normal text-muted">{e.end_time}</span></p>
    <div className="min-w-0"><p className="font-medium">{e.is_break ? e.label || "Break" : e.subject}</p>
      {!e.is_break && <p className="text-sm text-muted">{[e.faculty, e.room_number && `Room ${e.room_number}`].filter(Boolean).join(" · ")}</p>}</div>
  </li>)}</ul>
);

export function Timetable() {
  const [filter, setFilter] = useState({ branch_id: "", semester: "" });
  const [view, setView] = useState<"day" | "week">("day");
  const [selected, setSelected] = useState<number | null>(null);
  const q = useApi(`/student/timetable?branch_id=${filter.branch_id}&semester=${filter.semester}`);
  return <>
    <PageTitle title="Timetable" action={<div className="flex gap-2">{(["day", "week"] as const).map((v) =>
      <Button key={v} variant={view === v ? "primary" : "ghost"} onClick={() => setView(v)}>{v === "day" ? "Daily" : "Weekly"}</Button>)}</div>} />
    <State q={q}>{(d) => {
      const current = selected ?? d.today;
      return <>
        <div className="mb-4 grid grid-cols-2 gap-3 sm:max-w-md">
          <select aria-label="Branch" value={d.branch_id || ""} onChange={(e) => setFilter({ semester: String(d.semester || 1), branch_id: e.target.value })}>
            <option value="" disabled>Branch</option>{d.branches.map((b: any) => <option key={b.id} value={b.id}>{b.name}</option>)}</select>
          <select aria-label="Semester" value={d.semester || ""} onChange={(e) => setFilter({ branch_id: String(d.branch_id), semester: e.target.value })}>
            <option value="" disabled>Semester</option>{[1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12].map((s) => <option key={s} value={s}>Semester {s}</option>)}</select>
        </div>
        {!d.entries.length ? <Card><Empty>No timetable has been published for this branch and semester.</Empty></Card> : view === "day" ? <>
          <div className="mb-3 flex gap-2 overflow-x-auto pb-1">{DAYS.map((n, i) =>
            <Button key={n} variant={current === i + 1 ? "primary" : "ghost"} onClick={() => setSelected(i + 1)}>{n.slice(0, 3)}</Button>)}</div>
          <Card title={DAYS[current - 1]}>{d.entries.some((e: any) => e.day === current) ? <Slots entries={d.entries.filter((e: any) => e.day === current)} /> : <Empty>No classes.</Empty>}</Card>
        </> : <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">{DAYS.map((n, i) => {
          const list = d.entries.filter((e: any) => e.day === i + 1);
          return list.length ? <Card key={n} title={n}><Slots entries={list} /></Card> : null;
        })}</div>}
      </>;
    }}</State>
  </>;
}

export function Examinations() {
  const q = useApi("/student/examinations");
  const [type, setType] = useState("");
  return <>
    <PageTitle title="Examinations and Results" />
    <State q={q}>{(d) => {
      const list = d.schedule.filter((e: any) => !type || e.exam_type === type);
      return <div className="grid gap-4 xl:grid-cols-2">
        <Card title="Schedule" action={<select aria-label="Exam type" className="!w-auto" value={type} onChange={(e) => setType(e.target.value)}>
          <option value="">All exams</option><option value="internal">Internal</option><option value="semester">Semester</option><option value="practical">Practical</option></select>}>
          {list.length ? <ul className="divide-y divide-line">{list.map((e: any) => <li key={e.id} className="py-3">
            <div className="flex flex-wrap justify-between gap-2"><p className="font-medium">{e.code} {e.subject}</p><Badge>{e.exam_type}</Badge></div>
            <p className="text-sm">{day(e.exam_date)} · {e.start_time} to {e.end_time}{e.room_number && ` · Room ${e.room_number}, ${e.building}`}</p>
            <p className="text-sm text-muted">{e.exam}{e.instructions && ` · ${e.instructions}`}</p></li>)}</ul> : <Empty>No exam schedule uploaded.</Empty>}
        </Card>
        <Card title="Your results">{d.results.length ? d.results.map((r: any, i: number) =>
          <Bar key={i} label={`${r.subject} · ${r.exam}`} value={100 * r.marks / r.max_marks} note={`${r.marks}/${r.max_marks}`} />) : <Empty>No results published yet.</Empty>}</Card>
      </div>;
    }}</State>
  </>;
}

export function FileButtons({ id, name, downloadable = true }: { id: number; name?: string; downloadable?: boolean }) {
  return <div className="flex flex-wrap gap-2">
    <Button variant="ghost" onClick={() => openFile(id)}>View</Button>
    {downloadable && <Button variant="ghost" onClick={() => openFile(id, name || "file")}>Download</Button>}
  </div>;
}

export function Syllabus() {
  const [f, set] = useState({ q: "", semester: "", branch_id: "" });
  const q = useApi(`/library/syllabus?${new URLSearchParams(f)}`);
  return <>
    <PageTitle title="Syllabus and Study Materials" />
    <div className="mb-4 grid gap-3 sm:grid-cols-3">
      <input type="search" aria-label="Search by subject" placeholder="Search by subject..." value={f.q} onChange={(e) => set({ ...f, q: e.target.value })} />
      <select aria-label="Branch" value={f.branch_id} onChange={(e) => set({ ...f, branch_id: e.target.value })}>
        <option value="">All branches</option>{q.data?.branches.map((b: any) => <option key={b.id} value={b.id}>{b.name}</option>)}</select>
      <select aria-label="Semester" value={f.semester} onChange={(e) => set({ ...f, semester: e.target.value })}>
        <option value="">All semesters</option>{[1, 2, 3, 4, 5, 6, 7, 8].map((s) => <option key={s} value={s}>Semester {s}</option>)}</select>
    </div>
    <State q={q}>{(d) => d.items.length ? <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">{d.items.map((m: any) =>
      <Card key={`${m.kind}-${m.id}`} title={m.title} action={<Badge>{m.kind}</Badge>}>
        <p className="text-sm font-medium">{m.code} {m.subject}</p>
        <p className="mb-3 text-sm text-muted">{m.department} · {m.branch} · Year {m.year}, Sem {m.semester}</p>
        <FileButtons id={m.file_id} name={m.file_name} downloadable={m.downloadable} /></Card>)}</div>
      : <Card><Empty>No documents found.</Empty></Card>}</State>
  </>;
}

const TONE: any = { pending: "amber", overdue: "red", submitted: "sky", graded: "green" };

export function Assignments() {
  const q = useApi("/student/assignments");
  const [open, setOpen] = useState<any>(null);
  const [note, setNote] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const a = useAction();
  const start = (x: any) => { setOpen(x); setNote(x.note || ""); setFile(null); };
  const send = () => a.run(async () => {
    const file_id = file ? (await uploadFile(file, "submission")).id : open.submission_file_id;
    await api(`/student/assignments/${open.id}/submit`, "POST", { file_id, note });
    setOpen(null); q.reload();
  });
  return <>
    <PageTitle title="Assignments" />
    <State q={q}>{(list) => list.length ? <div className="grid gap-4 md:grid-cols-2">{list.map((x: any) =>
      <Card key={x.id} title={x.title} action={<Badge tone={TONE[x.status]}>{x.status}</Badge>}>
        <p className="text-sm text-muted">{x.subject} · Due {when(x.due_at)} · {x.max_marks} marks</p>
        <p className="my-2 text-sm whitespace-pre-wrap">{x.description}</p>
        {x.marks !== null && <Notice>Marks: <b>{x.marks}/{x.max_marks}</b>{x.feedback && ` · ${x.feedback}`}</Notice>}
        {x.submitted_at && <p className="mb-2 text-sm">Submitted {when(x.submitted_at)}{x.submission_file_name && ` · ${x.submission_file_name}`}</p>}
        <div className="flex flex-wrap gap-2">
          {x.file_id && <Button variant="ghost" onClick={() => openFile(x.file_id, x.file_name)}>Reference file</Button>}
          {x.status !== "graded" && <Button onClick={() => start(x)}>{x.submission_id ? "Resubmit" : "Submit"}</Button>}
        </div>
      </Card>)}</div> : <Card><Empty>No assignments yet.</Empty></Card>}</State>
    {open && <Modal title={open.title} onClose={() => setOpen(null)}>
      <div className="space-y-3">
        <Field label="File (PDF, DOCX, image, ZIP or source code, up to 10 MB)"><input type="file" onChange={(e) => setFile(e.target.files?.[0] || null)} /></Field>
        <Field label="Note or answer"><textarea rows={4} value={note} onChange={(e) => setNote(e.target.value)} /></Field>
        <Notice error>{a.error}</Notice>
        <Button className="w-full" disabled={a.busy} onClick={send}>Submit assignment</Button>
      </div>
    </Modal>}
  </>;
}

export function Performance() {
  const q = useApi("/student/performance");
  return <>
    <PageTitle title="Academic Performance" />
    <State q={q}>{(d) => <div className="grid gap-4 lg:grid-cols-2">
      <Card title={`Marks${d.average_marks !== null ? ` · average ${d.average_marks}%` : ""}`}>{d.results.length ? d.results.map((r: any, i: number) =>
        <Bar key={i} label={`${r.subject} · ${r.exam}`} value={100 * r.marks / r.max_marks} note={`${r.marks}/${r.max_marks}`} />) : <Empty>No results published.</Empty>}</Card>
      <Card title={`Attendance${d.attendance_pct !== null ? ` · ${d.attendance_pct}%` : ""}`}>{d.attendance.length ? d.attendance.map((r: any) =>
        <Bar key={r.subject} label={r.subject} value={100 * r.attended / r.classes} note={`${r.attended}/${r.classes}`} />) : <Empty>No attendance recorded.</Empty>}</Card>
      <Card title="Assignments">
        <Bar label="Submitted" value={d.assignments.length ? 100 * d.submitted / d.assignments.length : 0} note={`${d.submitted} of ${d.assignments.length}`} />
        {d.assignments.filter((x: any) => x.marks !== null).map((x: any) => <Bar key={x.id} label={x.title} value={100 * x.marks / x.max_marks} note={`${x.marks}/${x.max_marks}`} />)}</Card>
      <Card title="Coding practice"><p className="text-sm">Solved {d.coding.solved} of {d.coding.total} · {d.coding.points} points · Accuracy {d.coding.accuracy === null ? "no data" : `${d.coding.accuracy}%`}</p>
        <div className="mt-3 flex flex-wrap gap-2">{d.coding.achievements.map((b: string) => <Badge key={b} tone="green">{b}</Badge>)}</div></Card>
    </div>}</State>
  </>;
}
