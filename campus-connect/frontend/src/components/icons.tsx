// Small line icons (24x24 grid).
const P: Record<string, string> = {
  home: "M3 11l9-8 9 8M5 10v10h5v-6h4v6h5V10", map: "M9 4l6 2 6-2v14l-6 2-6-2-6 2V6zM9 4v14M15 6v14",
  clock: "M12 3a9 9 0 100 18 9 9 0 000-18zM12 7v5l3 2", exam: "M6 3h9l4 4v14H6zM9 12h7M9 16h7M9 8h3",
  book: "M4 5a2 2 0 012-2h14v15H6a2 2 0 00-2 2zM4 20a2 2 0 002 1h14", tasks: "M4 7l2 2 3-3M4 16l2 2 3-3M12 8h8M12 17h8",
  chart: "M4 20V4M4 20h16M8 16v-5M13 16V8M18 16v-9", code: "M8 7l-5 5 5 5M16 7l5 5-5 5M14 5l-4 14",
  chat: "M4 4h16v12H9l-5 4z", mega: "M3 10v4h4l9 5V5l-9 5zM19 9a4 4 0 010 6", calendar: "M4 6h16v15H4zM4 10h16M8 3v5M16 3v5",
  user: "M12 4a4 4 0 100 8 4 4 0 000-8zM4 21c1-5 15-5 16 0", gear: "M12 9a3 3 0 100 6 3 3 0 000-6zM12 2v3M12 19v3M2 12h3M19 12h3M5 5l2 2M17 17l2 2M19 5l-2 2M7 17l-2 2",
  bell: "M6 16V10a6 6 0 0112 0v6l2 2H4zM10 21h4", menu: "M4 6h16M4 12h16M4 18h16", close: "M6 6l12 12M18 6L6 18",
  grid: "M4 4h6v6H4zM14 4h6v6h-6zM4 14h6v6H4zM14 14h6v6h-6z", eye: "M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12zM12 9a3 3 0 100 6 3 3 0 000-6z",
  flame: "M12 3c1 4 6 6 6 11a6 6 0 01-12 0c0-3 2-4 3-6 0 2 1 3 2 3 1-2 1-5 1-8z", check: "M4 12l5 5L20 6",
  search: "M11 4a7 7 0 100 14 7 7 0 000-14zM16 16l5 5", logout: "M10 4H5v16h5M15 8l4 4-4 4M19 12H9",
};
export function Icon({ name, size = 20, className = "" }: { name: string; size?: number; className?: string }) {
  return <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8"
    strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" className={`shrink-0 ${className}`}><path d={P[name] || P.grid} /></svg>;
}
