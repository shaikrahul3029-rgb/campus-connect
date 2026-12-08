import { useEffect, useRef, useState } from "react";
import { api, useApi, when } from "../lib/api";
import { Link } from "../lib/router";
import { Badge, Button, Card, Empty, Notice, PageTitle, State, useAction } from "../components/ui";
import { FileButtons } from "./Academic";

export function Announcements() {
  const q = useApi("/announcements?page_size=50");
  return <>
    <PageTitle title="Announcements" />
    <State q={q}>{(list) => list.length ? <div className="space-y-3">{list.map((a: any) =>
      <Card key={a.id} title={a.title} action={<div className="flex gap-2"><Badge>{a.category}</Badge>{a.priority !== "normal" && <Badge tone="red">{a.priority}</Badge>}</div>}>
        <p className="text-sm whitespace-pre-wrap">{a.description}</p><p className="my-2 text-xs text-muted">{when(a.publish_at)}</p>
        {a.file_id && <FileButtons id={a.file_id} name={a.file_name} />}</Card>)}</div> : <Card><Empty>No announcements yet.</Empty></Card>}</State>
  </>;
}

export function Events() {
  const q = useApi("/events");
  return <>
    <PageTitle title="College Events" />
    <State q={q}>{(list) => list.length ? <div className="grid gap-4 md:grid-cols-2">{list.map((e: any) =>
      <Card key={e.id} title={e.title}><p className="text-sm font-medium">{when(e.starts_at)}{e.ends_at && ` to ${when(e.ends_at)}`}</p>
        <p className="text-sm text-muted">{e.location}</p><p className="mt-2 text-sm">{e.description}</p></Card>)}</div> : <Card><Empty>No upcoming events.</Empty></Card>}</State>
  </>;
}

export function Notifications({ onChange }: { onChange: () => void }) {
  const q = useApi("/notifications?page_size=50");
  const done = () => { q.reload(); onChange(); };
  return <>
    <PageTitle title="Notifications" action={<Button variant="ghost" onClick={() => api("/notifications/read-all", "POST").then(done)}>Mark all as read</Button>} />
    <State q={q}>{(d) => d.items.length ? <Card><ul className="divide-y divide-line">{d.items.map((n: any) =>
      <li key={n.id} className="flex items-start justify-between gap-3 py-3">
        <Link to={n.link || "/notifications"} onClick={() => api(`/notifications/${n.id}/read`, "POST").then(onChange)} className={`min-w-0 ${n.read_at ? "text-muted" : ""}`}>
          <p className={n.read_at ? "" : "font-semibold"}>{n.title}</p><p className="text-sm">{n.body}</p><p className="text-xs text-muted">{when(n.created_at)}</p></Link>
        {!n.read_at && <Button variant="ghost" onClick={() => api(`/notifications/${n.id}/read`, "POST").then(done)}>Mark read</Button>}
      </li>)}</ul></Card> : <Card><Empty>You are all caught up.</Empty></Card>}</State>
  </>;
}

export function ModulePage({ moduleKey, name }: { moduleKey: string; name: string }) {
  const q = useApi(`/modules/${moduleKey}/items`);
  return <>
    <PageTitle title={name} />
    <State q={q}>{(list) => list.length ? <div className="grid gap-4 md:grid-cols-2">{list.map((i: any) =>
      <Card key={i.id} title={i.title}><p className="text-sm whitespace-pre-wrap">{i.description}</p>
        <p className="mt-2 text-sm text-muted whitespace-pre-wrap">{i.details}</p>{i.file_id && <FileButtons id={i.file_id} name={i.file_name} />}</Card>)}</div>
      : <Card><Empty>Nothing has been uploaded here yet.</Empty></Card>}</State>
  </>;
}

export function Coding() {
  const q = useApi("/coding/problems");
  const [language, setLanguage] = useState("");
  const [open, setOpen] = useState<any>(null);
  const [answer, setAnswer] = useState("");
  const [result, setResult] = useState<any>(null);
  const a = useAction();
  const pick = (p: any) => { setOpen(p); setAnswer(""); setResult(null); };
  const send = () => a.run(async () => { setResult(await api(`/coding/problems/${open.id}/submit`, "POST", { answer })); q.reload(); });
  return <>
    <PageTitle title="Coding Practice" />
    <State q={q}>{(d) => <>
      <div className="mb-4 grid grid-cols-2 gap-3 lg:grid-cols-5">{[["Attempted", d.stats.attempted], ["Solved", d.stats.solved],
        ["Accuracy", d.stats.accuracy === null ? "No data" : `${d.stats.accuracy}%`], ["Points", d.stats.points], ["Progress", d.stats.progress === null ? "No data" : `${d.stats.progress}%`]].map(([k, v]) =>
        <Card key={k}><p className="text-2xl font-bold">{v}</p><p className="text-sm text-muted">{k}</p></Card>)}</div>
      <div className="mb-3 flex flex-wrap gap-2">{d.stats.achievements.map((b: string) => <Badge key={b} tone="green">{b}</Badge>)}</div>
      {open ? <Card title={open.title} action={<Button variant="ghost" onClick={() => setOpen(null)}>Back to list</Button>}>
        <p className="mb-3 whitespace-pre-wrap">{open.statement}</p>
        {open.kind === "mcq" ? <fieldset className="space-y-2">{open.options.split("\n").filter((o: string) => o.trim()).map((o: string, i: number) =>
          <label key={i} className="flex cursor-pointer items-center gap-3 rounded-xl border border-line p-3">
            <input type="radio" name="option" checked={answer === String(i + 1)} onChange={() => { setAnswer(String(i + 1)); setResult(null); }} />{o}</label>)}</fieldset>
          : <>{open.sample_input && <p className="mb-2 text-sm">Sample input: <code className="rounded bg-soft px-2">{open.sample_input}</code></p>}
            {!d.execution_available && <Notice>Code checking is not configured on this server. Your code will be saved but not run.</Notice>}
            <textarea aria-label="Your code" rows={10} spellCheck={false} className="font-mono !text-sm" value={answer} onChange={(e) => setAnswer(e.target.value)} /></>}
        <Notice error>{a.error}</Notice>
        {result && <Notice error={result.status === "wrong" || result.status === "error"}>{result.output || result.status}</Notice>}
        <Button className="mt-3" disabled={!answer || a.busy} onClick={send}>Submit answer</Button>
      </Card> : <>
        <select aria-label="Language" className="mb-3 !w-auto" value={language} onChange={(e) => setLanguage(e.target.value)}>
          <option value="">All topics</option>{["Python", "C", "Java", "C++", "HTML/CSS", "Fundamentals"].map((l) => <option key={l}>{l}</option>)}</select>
        {d.problems.filter((p: any) => !language || p.language === language).length ? <div className="grid gap-3 md:grid-cols-2">
          {d.problems.filter((p: any) => !language || p.language === language).map((p: any) =>
            <Card key={p.id} title={p.title} action={p.solved && <Badge tone="green">Solved</Badge>}>
              <p className="mb-3 text-sm text-muted">{p.language} · {p.difficulty} · {p.kind === "mcq" ? "Multiple choice" : "Coding"} · {p.points} points</p>
              <Button onClick={() => pick(p)}>{p.solved ? "Practise again" : "Solve"}</Button></Card>)}
        </div> : <Card><Empty>No challenges added for this topic yet.</Empty></Card>}
      </>}
    </>}</State>
  </>;
}

const SUGGESTED = ["Where is the computer laboratory?", "What is today's timetable?", "When is the next examination?",
  "What assignments are pending?", "Are there any new announcements?", "Where is the library?", "Where can I find the syllabus?"];

export function Assistant() {
  const history = useApi("/chatbot/history");
  const [cid, setCid] = useState<number | null>(null);
  const [messages, setMessages] = useState<any[]>([]);
  const [input, setInput] = useState("");
  const a = useAction();
  const end = useRef<HTMLDivElement>(null);
  useEffect(() => { end.current?.scrollIntoView({ block: "nearest" }); }, [messages]);
  const send = (text: string) => text.trim() && a.run(async () => {
    const r = await api("/chatbot/message", "POST", { message: text, conversation_id: cid });
    setCid(r.conversation_id); setInput("");
    setMessages((m) => [...m, { role: "user", content: text }, { role: "assistant", content: r.reply, sources: r.sources }]);
    history.reload();
  });
  const load = (id: number | null) => a.run(async () => { setCid(id); setMessages(id ? await api(`/chatbot/history?conversation_id=${id}`) : []); });
  return <>
    <PageTitle title="Campus Connect Assistant" sub="Answers come only from your college's records"
      action={<div className="flex gap-2"><select aria-label="Conversation history" className="!w-48" value={cid || ""} onChange={(e) => load(Number(e.target.value) || null)}>
        <option value="">New conversation</option>{history.data?.map((c: any) => <option key={c.id} value={c.id}>{c.title}</option>)}</select></div>} />
    <Card>
      <div className="mb-3 max-h-[55dvh] min-h-40 space-y-3 overflow-y-auto" aria-live="polite">
        {!messages.length && <Empty>Ask about rooms, classes, exams, assignments or notices.</Empty>}
        {messages.map((m, i) => <div key={i} className={`max-w-[88%] rounded-2xl px-4 py-2 text-sm ${m.role === "user" ? "ml-auto bg-sky text-night" : "bg-soft"}`}>
          <p className="whitespace-pre-wrap">{m.content}</p>
          {m.sources?.length > 0 && <p className="mt-2 text-xs">Source: {m.sources.map((s: any, j: number) => <Link key={j} to={s.link} className="mr-2 underline">{s.label}</Link>)}</p>}
        </div>)}
        <div ref={end} />
      </div>
      <div className="mb-3 flex gap-2 overflow-x-auto pb-1">{SUGGESTED.map((s) => <Button key={s} variant="ghost" className="shrink-0" onClick={() => send(s)}>{s}</Button>)}</div>
      <Notice error>{a.error}</Notice>
      <form className="flex gap-2" onSubmit={(e) => { e.preventDefault(); send(input); }}>
        <input aria-label="Your question" maxLength={500} value={input} onChange={(e) => setInput(e.target.value)} placeholder="Type your question" />
        <Button type="submit" disabled={a.busy || !input.trim()}>Send</Button></form>
    </Card>
  </>;
}
