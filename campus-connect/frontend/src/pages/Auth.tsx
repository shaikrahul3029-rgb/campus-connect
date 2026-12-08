import { useEffect, useState, type FormEvent } from "react";
import { api, setToken, uploadFile, useApi } from "../lib/api";
import { Link, navigate } from "../lib/router";
import { Button, Card, Field, Notice, Password, useAction } from "../components/ui";

const Shell = ({ children, wide }: { children: any; wide?: boolean }) => (
  <main className="flex min-h-dvh items-start justify-center px-4 py-8 sm:items-center">
    <div className={`w-full ${wide ? "max-w-2xl" : "max-w-md"}`}>
      <Link to="/login" className="mb-5 flex items-center justify-center gap-2 text-xl font-bold">
        <span className="grid size-10 place-items-center rounded-xl bg-sky text-night">CC</span>Campus Connect</Link>
      <Card>{children}</Card>
    </div>
  </main>
);
const submit = (fn: () => void) => (e: FormEvent) => { e.preventDefault(); fn(); };
const text = (label: string, state: any, set: any, key: string, type = "text", required = true) => (
  <Field label={label}><input type={type} required={required} value={state[key]} onChange={(e) => set({ ...state, [key]: e.target.value })} /></Field>
);
function Tabs({ role, setRole }: { role: string; setRole: (r: string) => void }) {
  return <div className="mb-4 grid grid-cols-2 gap-1 rounded-xl bg-soft p-1" role="tablist">
    {["student", "faculty"].map((r) => <button key={r} type="button" role="tab" aria-selected={role === r} onClick={() => setRole(r)}
      className={`rounded-lg py-2 text-sm font-semibold capitalize ${role === r ? "bg-sky text-night" : ""}`}>{r}</button>)}
  </div>;
}

export function Login({ onLogin }: { onLogin: () => void }) {
  const [role, setRole] = useState("student");
  const [f, set] = useState({ identifier: "", password: "", remember: false });
  const a = useAction();
  return <Shell>
    <h1 className="mb-3 text-center text-lg font-bold">Sign in to your campus</h1>
    <Tabs role={role} setRole={setRole} />
    <form className="space-y-3" onSubmit={submit(() => a.run(async () => {
      const r = await api("/auth/login", "POST", { ...f, role });
      setToken(r.token, f.remember); onLogin(); navigate(role === "student" ? "/home" : "/manage");
    }))}>
      {text("Email or phone number", f, set, "identifier")}
      <Password value={f.password} onChange={(password) => set({ ...f, password })} />
      <div className="flex items-center justify-between text-sm">
        <label className="flex items-center gap-2"><input type="checkbox" checked={f.remember} onChange={(e) => set({ ...f, remember: e.target.checked })} />Remember me</label>
        <Link to="/forgot" className="font-medium text-link">Forgot password?</Link>
      </div>
      <Notice error>{a.error}</Notice>
      <Button type="submit" className="w-full" disabled={a.busy}>Log in as {role}</Button>
    </form>
    <p className="mt-4 text-center text-sm">New here? <Link to="/register" className="font-semibold text-link">Create an account</Link></p>
    <p className="mt-1 text-center text-sm"><Link to="/register-college" className="text-muted underline">Register your school or college</Link></p>
  </Shell>;
}

export function Register() {
  const [role, setRole] = useState("student");
  const [f, set] = useState({ full_name: "", email: "", phone: "", password: "", confirm_password: "",
    college: new URLSearchParams(location.search).get("college") || "", person_code: "", branch_id: "", year: "1", semester: "1" });
  const [college, setCollege] = useState<any>(null);
  const a = useAction();
  useEffect(() => {
    setCollege(null);
    if (f.college.trim().length < 3) return;
    const t = setTimeout(() => api(`/public/join?college=${encodeURIComponent(f.college)}`).then(setCollege).catch(() => setCollege(false)), 400);
    return () => clearTimeout(t);
  }, [f.college]);
  return <Shell>
    <h1 className="mb-3 text-center text-lg font-bold">Create your account</h1>
    <Tabs role={role} setRole={setRole} />
    {a.ok ? <><Notice>{a.ok}</Notice><Button className="w-full" onClick={() => navigate("/login")}>Go to login</Button></> :
    <form className="space-y-3" onSubmit={submit(() => {
      let message = "";
      a.run(async () => {
        const student = role === "student";
        message = (await api("/auth/register", "POST", { ...f, role, branch_id: student ? Number(f.branch_id) : null,
          year: student ? Number(f.year) : null, semester: student ? Number(f.semester) : null })).message;
      }).then((ok) => ok && a.run(async () => {}, message));
    })}>
      {text("Invitation code or college link", f, set, "college")}
      {college && <Notice>Joining <b>{college.name}</b></Notice>}
      {college === false && <Notice error>No college matches that code or link yet.</Notice>}
      {text("Full name", f, set, "full_name")}
      {text("Email address", f, set, "email", "email")}
      {text("Phone number", f, set, "phone", "tel")}
      {text(role === "student" ? "Student ID" : "Faculty ID", f, set, "person_code")}
      {role === "student" && <>
        <Field label="Branch"><select required value={f.branch_id} onChange={(e) => set({ ...f, branch_id: e.target.value })}>
          <option value="">{college ? "Choose a branch" : "Enter your college first"}</option>
          {college && college.branches.map((b: any) => <option key={b.id} value={b.id}>{b.name}</option>)}</select></Field>
        <div className="grid grid-cols-2 gap-3">{text("Year", f, set, "year", "number")}{text("Semester", f, set, "semester", "number")}</div>
      </>}
      <Password value={f.password} autoComplete="new-password" onChange={(password) => set({ ...f, password })} />
      <Password label="Confirm password" value={f.confirm_password} autoComplete="new-password" onChange={(confirm_password) => set({ ...f, confirm_password })} />
      <p className="text-xs text-muted">At least 8 characters, with a letter and a number.</p>
      <Notice error>{a.error}</Notice>
      <Button type="submit" className="w-full" disabled={a.busy}>Sign up</Button>
    </form>}
    <p className="mt-4 text-center text-sm">Have an account? <Link to="/login" className="font-semibold text-link">Log in</Link></p>
  </Shell>;
}

export function Forgot() {
  const [step, setStep] = useState(1);
  const [f, set] = useState({ email: "", otp: "", reset_token: "", password: "", confirm_password: "" });
  const a = useAction();
  const next = () => a.run(async () => {
    if (step === 1) await api("/auth/forgot-password", "POST", { email: f.email });
    if (step === 2) { const r = await api("/auth/verify-otp", "POST", { email: f.email, otp: f.otp }); set({ ...f, reset_token: r.reset_token }); }
    if (step === 3) await api("/auth/reset-password", "POST", { email: f.email, reset_token: f.reset_token, password: f.password, confirm_password: f.confirm_password });
    setStep(step + 1);
  });
  return <Shell>
    <h1 className="mb-3 text-lg font-bold">Reset password</h1>
    {step === 4 ? <><Notice>Password changed successfully.</Notice><Button className="w-full" onClick={() => navigate("/login")}>Log in</Button></> :
    <form className="space-y-3" onSubmit={submit(next)}>
      {step === 1 && text("Registered email", f, set, "email", "email")}
      {step === 2 && <><Notice>If {f.email} is registered, a six-digit code has been sent to it.</Notice>{text("Six-digit code", f, set, "otp")}</>}
      {step === 3 && <><Password label="New password" value={f.password} autoComplete="new-password" onChange={(password) => set({ ...f, password })} />
        <Password label="Confirm new password" value={f.confirm_password} autoComplete="new-password" onChange={(confirm_password) => set({ ...f, confirm_password })} /></>}
      <Notice error>{a.error}</Notice>
      <Button type="submit" className="w-full" disabled={a.busy}>{["Send code", "Verify code", "Change password"][step - 1]}</Button>
    </form>}
    <p className="mt-4 text-center text-sm"><Link to="/login" className="text-link">Back to login</Link></p>
  </Shell>;
}

export function RegisterCollege({ onLogin }: { onLogin: () => void }) {
  const [f, set] = useState({ name: "", institution_type: "college", address: "", description: "", contact_email: "", contact_phone: "",
    academic_year: "2026-27", departments: "Computer Science: CSE, AI & ML\nElectronics: ECE", admin_staff_id: "",
    full_name: "", email: "", phone: "", password: "", confirm_password: "" });
  const [logo, setLogo] = useState<File | null>(null);
  const [done, setDone] = useState<any>(null);
  const a = useAction();
  const create = () => a.run(async () => {
    const { full_name, email, phone, password, confirm_password, departments, ...inst } = f;
    const parsed = departments.split("\n").filter((l) => l.trim()).map((l) => {
      const [name, rest = ""] = l.split(":");
      return { name: name.trim(), branches: rest.split(",").map((b) => b.trim()).filter(Boolean) };
    });
    const made = await api("/institutions", "POST", { ...inst, departments: parsed, admin: { full_name, email, phone, password, confirm_password } });
    const { token } = await api("/auth/login", "POST", { identifier: email, password });
    setToken(token);
    let warning = "";
    if (logo) try {
      const file = await uploadFile(logo, "logo");
      const s = await api("/settings");
      const keys = ["name", "institution_type", "address", "description", "contact_email", "contact_phone", "academic_year", "timezone"];
      await api(`/institutions/${s.institution.id}`, "PUT", { ...Object.fromEntries(keys.map((k) => [k, s.institution[k]])), logo_file_id: file.id });
    } catch (e: any) { warning = `Logo not saved: ${e.message}`; }
    setDone({ ...made, warning });
  });
  if (done) return <Shell wide>
    <h1 className="text-lg font-bold">Your portal is ready</h1>
    <dl className="my-4 space-y-3 text-sm">
      {[["Portal link", location.origin + done.portal_path], ["Student invitation code", done.student_code], ["Faculty invitation code", done.faculty_code]].map(([k, v]) =>
        <div key={k}><dt className="text-muted">{k}</dt><dd className="font-mono text-base font-semibold break-all">{v}</dd></div>)}
    </dl>
    <Notice error>{done.warning}</Notice>
    <Button className="w-full" onClick={() => { onLogin(); navigate("/manage"); }}>Open admin dashboard</Button>
  </Shell>;
  return <Shell wide>
    <h1 className="mb-3 text-lg font-bold">Register your institution</h1>
    <form className="space-y-3" onSubmit={submit(create)}>
      <div className="grid gap-3 sm:grid-cols-2">
        {text("Institution name", f, set, "name")}
        <Field label="Type"><select value={f.institution_type} onChange={(e) => set({ ...f, institution_type: e.target.value })}>
          {["school", "college", "university", "institute"].map((t) => <option key={t}>{t}</option>)}</select></Field>
        {text("Contact email", f, set, "contact_email", "email", false)}
        {text("Contact phone", f, set, "contact_phone", "tel", false)}
        {text("Academic year", f, set, "academic_year")}
        <Field label="Logo (PNG, JPG, WEBP)"><input type="file" accept="image/png,image/jpeg,image/webp" onChange={(e) => setLogo(e.target.files?.[0] || null)} /></Field>
      </div>
      {text("Full address", f, set, "address")}
      <Field label="Description"><textarea rows={2} value={f.description} onChange={(e) => set({ ...f, description: e.target.value })} /></Field>
      <Field label="Departments and branches (one department per line, as Department: Branch, Branch)">
        <textarea rows={3} required value={f.departments} onChange={(e) => set({ ...f, departments: e.target.value })} /></Field>
      <h2 className="pt-2 font-semibold">Administrator account</h2>
      <div className="grid gap-3 sm:grid-cols-2">
        {text("Full name", f, set, "full_name")}{text("Staff ID", f, set, "admin_staff_id")}
        {text("Email", f, set, "email", "email")}{text("Phone", f, set, "phone", "tel")}
        <Password value={f.password} autoComplete="new-password" onChange={(password) => set({ ...f, password })} />
        <Password label="Confirm password" value={f.confirm_password} autoComplete="new-password" onChange={(confirm_password) => set({ ...f, confirm_password })} />
      </div>
      <Notice error>{a.error}</Notice>
      <Button type="submit" className="w-full" disabled={a.busy}>Create portal</Button>
    </form>
  </Shell>;
}

export function Portal({ slug }: { slug: string }) {
  const q = useApi(`/institutions/${encodeURIComponent(slug)}`);
  const c = q.data;
  return <Shell>
    <Notice error>{q.error}</Notice>
    {c && <div className="text-center">
      {c.logo_file_id && <img src={`/api/public/logo/${c.slug}`} alt="" className="mx-auto mb-3 h-20 object-contain" />}
      <h1 className="text-xl font-bold">{c.name}</h1>
      <p className="text-sm text-muted capitalize">{c.institution_type} · {c.academic_year}</p>
      <p className="mt-3 text-sm">{c.description}</p>
      <p className="mt-2 text-sm text-muted">{c.address}<br />{[c.contact_email, c.contact_phone].filter(Boolean).join(" · ")}</p>
      <div className="mt-5 grid grid-cols-2 gap-3">
        <Button onClick={() => navigate("/login")}>Log in</Button>
        <Button variant="ghost" onClick={() => navigate(`/register?college=${c.slug}`)}>Sign up</Button>
      </div>
    </div>}
  </Shell>;
}
