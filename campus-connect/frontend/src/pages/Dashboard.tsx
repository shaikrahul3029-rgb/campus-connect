import { useApi, day, when } from "../lib/api";
import { Link } from "../lib/router";
import { Badge, Bar, Card, Empty, PageTitle, State } from "../components/ui";
import { Icon } from "../components/icons";
import { Slots } from "./Academic";

const More = ({ to, children = "View all" }: { to: string; children?: string }) => <Link to={to} className="text-sm font-medium text-link">{children}</Link>;

export function Dashboard({ me }: { me: any }) {
  const q = useApi("/student/dashboard");
  return <>
    <PageTitle title={`Welcome back, ${me.full_name.split(" ")[0]}!`}
      sub={`${me.institution.name} · ${me.branch || "No branch"} · Year ${me.year ?? "-"}, Semester ${me.semester ?? "-"} · ID ${me.person_code}`} />
    <State q={q}>{(d) => {
      const stats = [["Assignments submitted", d.submitted, "check"], ["Pending assignments", d.pending, "tasks"],
        ["Average marks", d.average_marks === null ? "No data" : `${d.average_marks}%`, "chart"],
        ["Attendance", d.attendance_pct === null ? "No data" : `${d.attendance_pct}%`, "calendar"],
        ["Login streak", `${d.login_streak} day${d.login_streak === 1 ? "" : "s"}`, "flame"],
        ["Coding progress", d.coding.progress === null ? "No data" : `${d.coding.solved}/${d.coding.total}`, "code"]];
      return <>
        <div className="mb-4 grid grid-cols-2 gap-3 lg:grid-cols-3 2xl:grid-cols-6">
          {stats.map(([label, value, icon]) => <Card key={label}><div className="mb-2 grid size-9 place-items-center rounded-xl bg-soft text-link"><Icon name={icon as string} /></div>
            <p className="text-2xl font-bold">{value}</p><p className="text-sm text-muted">{label}</p></Card>)}
        </div>
        <div className="grid gap-4 lg:grid-cols-2">
          <Card title="Today's timetable" action={<More to="/timetable" />}>{d.today.length ? <Slots entries={d.today} /> : <Empty>No classes listed for today.</Empty>}</Card>
          <Card title="Academic performance" action={<More to="/performance" />}>
            {d.results.length ? d.results.slice(-6).map((r: any, i: number) => <Bar key={i} label={`${r.subject} · ${r.exam}`} value={100 * r.marks / r.max_marks} />)
              : <Empty>No results published yet.</Empty>}</Card>
          <Card title="Upcoming examinations" action={<More to="/examinations" />}>
            {d.exams.length ? <ul className="divide-y divide-line">{d.exams.map((e: any) => <li key={e.id} className="py-2">
              <p className="font-medium">{e.subject}</p><p className="text-sm text-muted">{day(e.exam_date)}, {e.start_time} · {e.exam}{e.room_number && ` · Room ${e.room_number}`}</p></li>)}</ul>
              : <Empty>No upcoming exams uploaded.</Empty>}</Card>
          <Card title="Pending assignments" action={<More to="/assignments" />}>
            {d.pending_assignments.length ? <ul className="divide-y divide-line">{d.pending_assignments.map((a: any) => <li key={a.id} className="py-2">
              <p className="font-medium">{a.title}</p><p className="text-sm text-muted">Due {when(a.due_at)}</p></li>)}</ul> : <Empty>Nothing pending.</Empty>}</Card>
          <Card title="Recent announcements" action={<More to="/announcements" />}>
            {d.announcements.length ? <ul className="divide-y divide-line">{d.announcements.map((a: any) => <li key={a.id} className="py-2">
              <p className="font-medium">{a.title} {a.priority !== "normal" && <Badge tone="red">{a.priority}</Badge>}</p><p className="line-clamp-2 text-sm text-muted">{a.description}</p></li>)}</ul>
              : <Empty>No announcements.</Empty>}</Card>
          <Card title="Recently uploaded syllabus" action={<More to="/syllabus" />}>
            {d.syllabus.length ? <ul className="divide-y divide-line">{d.syllabus.map((s: any) => <li key={s.id} className="py-2">
              <p className="font-medium">{s.title}</p><p className="text-sm text-muted">{s.subject}</p></li>)}</ul> : <Empty>No syllabus uploaded.</Empty>}</Card>
          <Card title="Upcoming college events" action={<More to="/events" />}>
            {d.events.length ? <ul className="divide-y divide-line">{d.events.map((e: any) => <li key={e.id} className="py-2">
              <p className="font-medium">{e.title}</p><p className="text-sm text-muted">{when(e.starts_at)}{e.location && ` · ${e.location}`}</p></li>)}</ul> : <Empty>No upcoming events.</Empty>}</Card>
          <Card title="Campus map"><p className="mb-3 text-sm text-muted">Find classrooms, labs, offices and more.</p>
            <Link to="/campus" className="inline-flex min-h-10 items-center gap-2 rounded-xl bg-sky px-4 text-sm font-semibold text-night"><Icon name="map" />Explore campus</Link></Card>
        </div>
      </>;
    }}</State>
  </>;
}
