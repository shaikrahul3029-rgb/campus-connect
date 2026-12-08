import { useEffect, useState } from "react";
import { fileUrl, useApi } from "../lib/api";
import { Badge, Button, Card, Empty, PageTitle, State } from "../components/ui";

export const CATEGORIES = ["Classroom", "Computer Lab", "Physics Lab", "Chemistry Lab", "Library", "Principal Office",
  "Faculty Room", "Administrative Office", "Seminar Hall", "Auditorium", "Canteen", "Other"];

export function CampusMap({ fileId, pins, onPlace, onPick }: { fileId: number; pins: any[]; onPlace?: (x: number, y: number) => void; onPick?: (p: any) => void }) {
  const [url, setUrl] = useState("");
  useEffect(() => { fileUrl(fileId).then(setUrl).catch(() => setUrl("")); }, [fileId]);
  if (!url) return <Empty>Loading map...</Empty>;
  return <div className="relative overflow-hidden rounded-xl border border-line">
    <img src={url} alt="Campus map" className={`block w-full ${onPlace ? "cursor-crosshair" : ""}`} onClick={(e) => {
      const r = e.currentTarget.getBoundingClientRect();
      onPlace?.(Math.round(1000 * (e.clientX - r.left) / r.width) / 10, Math.round(1000 * (e.clientY - r.top) / r.height) / 10);
    }} />
    {pins.map((p) => <button key={p.id} type="button" onClick={() => onPick?.(p)} title={p.name} aria-label={p.name}
      style={{ left: `${p.map_x}%`, top: `${p.map_y}%` }}
      className="absolute -translate-x-1/2 -translate-y-1/2 rounded-full border-2 border-night bg-sky px-1.5 py-0.5 text-[10px] font-bold text-night sm:px-2 sm:text-xs">{p.room_number}</button>)}
  </div>;
}

export function Campus() {
  const [q, setQ] = useState("");
  const [category, setCategory] = useState("");
  const [page, setPage] = useState(1);
  const rooms = useApi(`/campus/rooms?page=${page}&q=${encodeURIComponent(q)}&category=${encodeURIComponent(category)}`);
  const map = useApi("/campus/map");
  const pick = (p: any) => { setQ(p.room_number); setCategory(""); setPage(1); };
  return <>
    <PageTitle title="Explore Campus" sub="Search rooms, labs and offices" />
    {map.data?.map && <Card title={map.data.map.title} className="mb-4"><CampusMap fileId={map.data.map.file_id} pins={map.data.pins} onPick={pick} />
      <p className="mt-2 text-xs text-muted">Tap a marker to see that room below.</p></Card>}
    <div className="mb-4 grid gap-3 sm:grid-cols-[1fr_16rem]">
      <input type="search" aria-label="Search rooms" placeholder="Search by name, number, building..." value={q} onChange={(e) => { setQ(e.target.value); setPage(1); }} />
      <select aria-label="Category" value={category} onChange={(e) => { setCategory(e.target.value); setPage(1); }}>
        <option value="">All categories</option>{CATEGORIES.map((c) => <option key={c}>{c}</option>)}</select>
    </div>
    <State q={rooms}>{(d) => d.items.length === 0 ? <Card><Empty>No rooms match. If one is missing, it has not been uploaded yet.</Empty></Card> : <>
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">{d.items.map((r: any) => <Card key={r.id} title={r.name} action={<Badge>{r.category}</Badge>}>
        <p className="text-sm font-medium">Room {r.room_number} · {r.building} · Floor {r.floor}</p>
        {[["Department", r.department], ["About", r.description], ["Facilities", r.facilities], ["Hours", r.opening_hours]].map(([k, v]) =>
          v && <p key={k} className="mt-1 text-sm text-muted"><b>{k}:</b> {v}</p>)}
      </Card>)}</div>
      {d.total > d.page_size && <div className="mt-4 flex items-center justify-center gap-3">
        <Button variant="ghost" disabled={page === 1} onClick={() => setPage(page - 1)}>Previous</Button><span className="text-sm">Page {page}</span>
        <Button variant="ghost" disabled={page * d.page_size >= d.total} onClick={() => setPage(page + 1)}>Next</Button></div>}
    </>}</State>
  </>;
}
