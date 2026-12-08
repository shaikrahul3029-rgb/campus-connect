import { useCallback, useEffect, useState } from "react";
import { api, fileUrl, getToken, setToken, useApi } from "./lib/api";
import { Link, navigate, Redirect, usePath } from "./lib/router";
import { Icon } from "./components/icons";
import { Card, Empty, Notice } from "./components/ui";
import { Forgot, Login, Portal, Register, RegisterCollege } from "./pages/Auth";
import { Dashboard } from "./pages/Dashboard";
import { Campus } from "./pages/Campus";
import { Assignments, Examinations, Performance, Syllabus, Timetable } from "./pages/Academic";
import { Announcements, Assistant, Coding, Events, ModulePage, Notifications } from "./pages/Social";
import { Profile, Settings } from "./pages/Settings";
import { Manage, SECTIONS } from "./pages/Manage";

type Item = [string, string, string];
const STUDENT: Item[] = [["/home", "Home", "home"], ["/campus", "Campus Explorer", "map"], ["/timetable", "Timetable", "clock"],
  ["/examinations", "Examinations", "exam"], ["/syllabus", "Syllabus", "book"], ["/assignments", "Assignments", "tasks"],
  ["/performance", "Academic Performance", "chart"], ["/coding", "Coding Practice", "code"], ["/assistant", "AI Assistant", "chat"],
  ["/announcements", "Announcements", "mega"], ["/events", "College Events", "calendar"], ["/profile", "Profile", "user"], ["/settings", "Settings", "gear"]];

function applyTheme(theme: string) {
  const dark = theme === "dark" || (theme === "system" && matchMedia("(prefers-color-scheme: dark)").matches);
  document.documentElement.classList.toggle("dark", dark);
}

function Avatar({ me }: { me: any }) {
  const [url, setUrl] = useState("");
  useEffect(() => { setUrl(""); if (me.avatar_file_id) fileUrl(me.avatar_file_id).then(setUrl).catch(() => {}); }, [me.avatar_file_id]);
  return url ? <img src={url} alt="" className="size-9 rounded-full object-cover" />
    : <span className="grid size-9 place-items-center rounded-full bg-sky text-sm font-bold text-night">{me.full_name[0]}</span>;
}

function NavList({ items, path, onPick }: { items: Item[]; path: string; onPick?: () => void }) {
  return <nav aria-label="Main"><ul className="space-y-0.5">{items.map(([to, label, icon]) => <li key={to}>
    <Link to={to} onClick={onPick} aria-current={path === to ? "page" : undefined}
      className={`flex min-h-10 items-center gap-3 rounded-xl px-3 text-sm font-medium transition ${path === to ? "bg-sky text-night" : "hover:bg-soft"}`}>
      <Icon name={icon} size={18} />{label}</Link></li>)}</ul></nav>;
}

function Shell({ path, me, modules, refresh, logout }: any) {
  const [drawer, setDrawer] = useState(false);
  const [menu, setMenu] = useState(false);
  const unread = useApi("/notifications?page_size=1");
  useEffect(() => { setDrawer(false); setMenu(false); unread.reload(); }, [path]);
  const student = me.role === "student";
  const enabled = modules.filter((m: any) => m.enabled);
  const moduleItems: Item[] = enabled.map((m: any) => [`/modules/${m.key}`, m.name, "grid"]);
  const allowed = (perm?: string) => !perm || me.role === "admin" || me.permissions.includes(perm);
  const nav: Item[] = student
    ? [...STUDENT.slice(0, 11), ...moduleItems, ...STUDENT.slice(11)]
    : [...SECTIONS.filter((s) => allowed(s[3])).map((s) => [s[0] ? `/manage/${s[0]}` : "/manage", s[1], s[2]] as Item),
       ["/campus", "View Campus", "map"], ["/assistant", "AI Assistant", "chat"], ["/profile", "Profile", "user"], ["/settings", "Settings", "gear"]];
  const bottom: Item[] = student ? [["/home", "Home", "home"], ["/timetable", "Timetable", "clock"], ["/assignments", "Tasks", "tasks"], ["/assistant", "Assistant", "chat"]]
    : [["/manage", "Overview", "home"], ["/campus", "Campus", "map"], ["/assistant", "Assistant", "chat"], ["/settings", "Settings", "gear"]];

  function page() {
    if (student) {
      const pages: Record<string, any> = { "/home": <Dashboard me={me} />, "/timetable": <Timetable />, "/examinations": <Examinations />,
        "/syllabus": <Syllabus />, "/assignments": <Assignments />, "/performance": <Performance />, "/coding": <Coding />, "/events": <Events /> };
      if (pages[path]) return pages[path];
    } else if (path === "/manage" || path.startsWith("/manage/")) return <Manage key={path} section={path.split("/")[2] || ""} me={me} refresh={refresh} />;
    if (path === "/campus") return <Campus />;
    if (path === "/assistant") return <Assistant />;
    if (path === "/announcements") return <Announcements />;
    if (path === "/notifications") return <Notifications onChange={unread.reload} />;
    if (path === "/profile") return <Profile me={me} />;
    if (path === "/settings") return <Settings me={me} refresh={refresh} logout={logout} />;
    const mod = path.startsWith("/modules/") && enabled.find((m: any) => m.key === path.split("/")[2]);
    // these two modules open their own live data rather than uploaded items
    if (mod && mod.key === "attendance") return student ? <Performance /> : <Redirect to="/manage/attendance" />;
    if (mod && mod.key === "resources") return <Syllabus />;
    if (mod) return <ModulePage key={mod.key} moduleKey={mod.key} name={mod.name} />;
    if (["/", "/login", "/register", "/home"].includes(path)) return <Redirect to={student ? "/home" : "/manage"} />;
    return <Card><Empty>Page not found.</Empty></Card>;
  }

  const brand = <div className="mb-4 flex items-center gap-2 px-1"><span className="grid size-9 shrink-0 place-items-center rounded-xl bg-sky font-bold text-night">CC</span>
    <div className="min-w-0"><p className="font-bold leading-tight">Campus Connect</p><p className="truncate text-xs text-muted">{me.institution.name}</p></div></div>;
  return <div className="min-h-dvh lg:pl-64">
    <aside className="fixed inset-y-0 left-0 hidden w-64 overflow-y-auto border-r border-line bg-card p-3 lg:block">{brand}<NavList items={nav} path={path} /></aside>
    <header className="sticky top-0 z-30 flex items-center justify-between gap-2 border-b border-line bg-card/95 px-4 py-2 backdrop-blur lg:justify-end">
      <p className="truncate font-bold lg:hidden">Campus Connect</p>
      <div className="flex items-center gap-2">
        <Link to="/notifications" aria-label={`Notifications, ${unread.data?.unread || 0} unread`} className="relative grid size-10 place-items-center rounded-xl hover:bg-soft">
          <Icon name="bell" />{unread.data?.unread > 0 && <span className="absolute top-0.5 right-0.5 min-w-4 rounded-full bg-red-600 px-1 text-center text-[10px] font-bold text-white">{unread.data.unread}</span>}</Link>
        <div className="relative">
          <button type="button" onClick={() => setMenu(!menu)} aria-expanded={menu} aria-label="Profile menu" className="flex items-center gap-2 rounded-xl p-1 hover:bg-soft">
            <Avatar me={me} /><span className="hidden text-sm font-medium sm:block">{me.full_name}</span></button>
          {menu && <div className="absolute right-0 mt-2 w-44 rounded-xl border border-line bg-card p-1 shadow-lg">
            <Link to="/profile" className="block rounded-lg px-3 py-2 text-sm hover:bg-soft">Profile</Link>
            <Link to="/settings" className="block rounded-lg px-3 py-2 text-sm hover:bg-soft">Settings</Link>
            <button type="button" onClick={logout} className="block w-full rounded-lg px-3 py-2 text-left text-sm hover:bg-soft">Log out</button></div>}
        </div>
      </div>
    </header>
    <main className="mx-auto max-w-7xl p-4 pb-24 sm:p-6 lg:pb-8">{page()}</main>
    <nav aria-label="Quick" className="fixed inset-x-0 bottom-0 z-30 grid grid-cols-5 border-t border-line bg-card pb-[env(safe-area-inset-bottom)] lg:hidden">
      {bottom.map(([to, label, icon]) => <Link key={to} to={to} className={`flex flex-col items-center py-2 text-[11px] ${path === to ? "font-bold text-link" : "text-muted"}`}><Icon name={icon} />{label}</Link>)}
      <button type="button" onClick={() => setDrawer(true)} className="flex flex-col items-center py-2 text-[11px] text-muted"><Icon name="menu" />Menu</button>
    </nav>
    {drawer && <div className="fixed inset-0 z-40 bg-black/50 lg:hidden" onClick={() => setDrawer(false)}>
      <div className="h-full w-72 max-w-[85%] overflow-y-auto bg-card p-3" onClick={(e) => e.stopPropagation()}>{brand}<NavList items={nav} path={path} onPick={() => setDrawer(false)} /></div></div>}
  </div>;
}

export function App() {
  const path = usePath();
  const [me, setMe] = useState<any>(null);
  const [modules, setModules] = useState<any[]>([]);
  const [error, setError] = useState("");
  const refresh = useCallback(() => {
    if (!getToken()) return;
    setError("");
    Promise.all([api("/settings"), api("/modules")]).then(([s, m]) => { setMe(s); setModules(m); }).catch((e) => setError(e.message));
  }, []);
  useEffect(refresh, [refresh]);
  useEffect(() => {
    const theme = me?.theme || "system";
    applyTheme(theme);
    const mq = matchMedia("(prefers-color-scheme: dark)");
    const on = () => applyTheme(theme);
    mq.addEventListener("change", on);
    return () => mq.removeEventListener("change", on);
  }, [me?.theme]);
  const logout = async () => { await api("/auth/logout", "POST").catch(() => {}); setToken(null); setMe(null); navigate("/login"); };

  if (path.startsWith("/college/")) return <Portal slug={path.split("/")[2]} />;
  if (path === "/forgot") return <Forgot />;
  if (path === "/register-college" && !me) return <RegisterCollege onLogin={refresh} />;
  if (!getToken()) {
    if (path === "/register") return <Register />;
    if (path !== "/login") return <Redirect to="/login" />;
    return <Login onLogin={refresh} />;
  }
  if (!me) return <main className="p-8 text-center">{error ? <><Notice error>{error}</Notice><button type="button" className="underline" onClick={logout}>Sign out</button></> : "Loading..."}</main>;
  return <Shell path={path} me={me} modules={modules} refresh={refresh} logout={logout} />;
}
