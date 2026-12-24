import { FormEvent, ReactNode, useEffect, useState } from "react";
import { Navigate, NavLink, Route, Routes, useNavigate } from "react-router-dom";
import {
  BarChart3, BookOpen, ClipboardCheck, GraduationCap, LogOut, Settings,
  UserCog, Users, FileUp, Eye, EyeOff, Plus, Search, Trash2, RefreshCw,
  ShieldCheck, UserRound,
} from "lucide-react";
import { api, getToken } from "./services/api";

const nav = [
  { to: "/admin", label: "Dashboard", icon: BarChart3 },
  { to: "/admin/students", label: "Student Management", icon: Users },
  { to: "/admin/teachers", label: "Teacher Management", icon: UserCog },
  { to: "/admin/examinations", label: "Examination Management", icon: BookOpen },
  { to: "/admin/answer-sheets", label: "Answer Sheet Management", icon: FileUp },
  { to: "/admin/allocations", label: "Teacher Allocation", icon: GraduationCap },
  { to: "/admin/evaluations", label: "Evaluation Monitoring", icon: ClipboardCheck },
  { to: "/admin/settings", label: "Settings", icon: Settings },
];

function Login() {
  const navigate = useNavigate();
  const [role, setRole] = useState<"admin" | "teacher">("admin");
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  async function submit(event: FormEvent) {
    event.preventDefault();
    setLoading(true);
    setError("");
    try {
      const result = await api.login(username, password, role);
      if (role === "teacher") {
        localStorage.setItem("eunomia_teacher_token", result.access_token);
        localStorage.setItem("eunomia_role", "teacher");
        window.location.href = "/teacher/";
        return;
      }
      localStorage.setItem("eunomia_admin_token", result.access_token);
      localStorage.setItem("eunomia_role", "admin");
      navigate("/admin");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Login failed.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <main className="login-page">
      <section className="login-card">
        <div className="login-brand"><span>E</span><div><strong>EUNOMIA</strong><small>Academic Evaluation System</small></div></div>
        <div className="portal-toggle" role="tablist" aria-label="Portal">
          <button type="button" role="tab" aria-selected={role === "teacher"} className={role === "teacher" ? "active" : ""} onClick={() => { setRole("teacher"); setError(""); }}>
            <UserRound />Teacher Portal
          </button>
          <button type="button" role="tab" aria-selected={role === "admin"} className={role === "admin" ? "active" : ""} onClick={() => { setRole("admin"); setError(""); }}>
            <ShieldCheck />Admin Console
          </button>
        </div>
        <h1>{role === "admin" ? "Administrator login" : "Teacher login"}</h1>
        <p>{role === "admin" ? "Sign in to manage examinations and evaluations." : "Sign in to evaluate your allocated answer sheets."}</p>
        <form onSubmit={submit}>
          <label>Email or username<input value={username} onChange={e => setUsername(e.target.value)} autoComplete="username" required /></label>
          <label>Password
            <div className="password-field">
              <input type={showPassword ? "text" : "password"} value={password} onChange={e => setPassword(e.target.value)} autoComplete="current-password" required />
              <button type="button" onClick={() => setShowPassword(v => !v)} aria-label="Show or hide password">{showPassword ? <EyeOff /> : <Eye />}</button>
            </div>
          </label>
          {error && <div className="error">{error}</div>}
          <button className="primary" disabled={loading || !username || !password}>{loading ? "Signing in..." : "Sign in"}</button>
        </form>
      </section>
    </main>
  );
}

function Protected({ children }: { children: ReactNode }) {
  return getToken() ? <>{children}</> : <Navigate to="/login" replace />;
}

function Layout() {
  const navigate = useNavigate();
  function logout() {
    localStorage.removeItem("eunomia_admin_token");
    navigate("/login");
  }
  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand"><span>E</span><strong>EUNOMIA</strong></div>
        <nav>{nav.map(item => {
          const Icon = item.icon;
          return <NavLink key={item.to} to={item.to} end={item.to === "/admin"} className={({ isActive }) => `nav-item ${isActive ? "active" : ""}`}><Icon /><span>{item.label}</span></NavLink>;
        })}</nav>
        <button className="logout" onClick={logout}><LogOut /><span>Logout</span></button>
      </aside>
      <main className="main">
        <Routes>
          <Route index element={<Dashboard />} />
          <Route path="students" element={<Students />} />
          <Route path="teachers" element={<Teachers />} />
          <Route path="examinations" element={<Examinations />} />
          <Route path="answer-sheets" element={<AnswerSheets />} />
          <Route path="allocations" element={<Allocations />} />
          <Route path="evaluations" element={<Evaluations />} />
          <Route path="settings" element={<SettingsPage />} />
        </Routes>
      </main>
    </div>
  );
}

function PageHeader({ title, subtitle, action }: { title: string; subtitle?: string; action?: ReactNode }) {
  return <header className="page-header"><div><small>ADMINISTRATION</small><h1>{title}</h1>{subtitle && <p>{subtitle}</p>}</div>{action}</header>;
}

function Dashboard() {
  const [data, setData] = useState<any>(null);
  const [error, setError] = useState("");
  async function load() {
    try { setData(await api.get("/api/admin/dashboard")); } catch (err) { setError(err instanceof Error ? err.message : "Could not load dashboard."); }
  }
  useEffect(() => { load(); }, []);
  if (error) return <div className="page"><PageHeader title="Dashboard" /><div className="error">{error}</div></div>;
  if (!data) return <div className="page"><PageHeader title="Dashboard" /><div className="loading">Loading dashboard...</div></div>;
  const cards = [
    ["Total Students", data.total_students],
    ["Total Teachers", data.total_teachers],
    ["Total Examinations", data.total_examinations],
    ["Uploaded Answer Sheets", data.total_answer_sheets],
    ["Assigned Papers", data.assigned_papers],
    ["Pending Evaluations", data.pending_evaluations],
    ["In-Progress Evaluations", data.in_progress_evaluations],
    ["Completed Evaluations", data.completed_evaluations],
  ];
  return <div className="page">
    <PageHeader title="Dashboard" subtitle="Academic evaluation overview" action={<button className="secondary" onClick={load}><RefreshCw />Refresh</button>} />
    <div className="stats-grid">{cards.map(([label, value]) => <article key={String(label)}><small>{label}</small><strong>{value}</strong></article>)}</div>
    <div className="dashboard-grid">
      <section className="panel"><div className="panel-head"><h2>Recent examinations</h2></div><Table columns={["Examination", "Subject", "Date"]} rows={(data.recent_examinations || []).map((x: any) => [x.examination_name, x.subject, x.examination_date])} /></section>
      <section className="panel"><div className="panel-head"><h2>Teacher workload</h2></div><Table columns={["Teacher", "Assigned", "Completed"]} rows={(data.teacher_workload || []).map((x: any) => [x.teacher_name, x.assigned, x.completed])} /></section>
    </div>
  </div>;
}

function Table({ columns, rows }: { columns: string[]; rows: any[][] }) {
  return <div className="table-wrap"><table><thead><tr>{columns.map(c => <th key={c}>{c}</th>)}</tr></thead><tbody>{rows.length ? rows.map((row, i) => <tr key={i}>{row.map((cell, j) => <td key={j}>{cell ?? "—"}</td>)}</tr>) : <tr><td colSpan={columns.length} className="empty">No records found.</td></tr>}</tbody></table></div>;
}

function Students() {
  return <CrudPage kind="student" title="Student Management" endpoint="/api/admin/students" idField="student_id" fields={[
    ["student_id","Student ID"], ["register_number","Register Number"], ["full_name","Full Name"], ["email","Email"],
    ["department","Department"], ["semester","Current Semester"], ["academic_year","Academic Year"],
  ]} />;
}

function Teachers() {
  return <CrudPage kind="teacher" title="Teacher Management" endpoint="/api/admin/teachers" idField="teacher_id" fields={[
    ["teacher_id","Teacher ID"], ["full_name","Full Name"], ["email","Email"], ["department","Department"], ["designation","Designation"],
  ]} />;
}

function Examinations() {
  return <CrudPage kind="examination" title="Examination Management" endpoint="/api/admin/examinations" idField="examination_id" fields={[
    ["examination_id","Examination ID"], ["examination_name","Examination Name"], ["academic_year","Academic Year"],
    ["semester","Semester"], ["subject","Subject"], ["subject_code","Subject Code"], ["maximum_marks","Maximum Marks"],
    ["examination_date","Examination Date"], ["description","Description"],
  ]} />;
}

function CrudPage({ kind, title, endpoint, idField, fields }: {
  kind: string; title: string; endpoint: string; idField: string; fields: [string, string][];
}) {
  const [rows, setRows] = useState<any[]>([]);
  const [open, setOpen] = useState(false);
  const [editing, setEditing] = useState<any>(null);
  const [form, setForm] = useState<Record<string, string>>({});
  const [search, setSearch] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [answerKey, setAnswerKey] = useState<File | null>(null);
  const [rubric, setRubric] = useState<File | null>(null);

  async function load() {
    try { setRows(await api.get(endpoint)); setError(""); } catch (err) { setError(err instanceof Error ? err.message : "Could not load records."); }
  }
  useEffect(() => { load(); }, [endpoint]);

  function create() { setEditing(null); setForm({}); setOpen(true); }
  function edit(row: any) { setEditing(row); setForm(row); setOpen(true); }

  async function submit(event: FormEvent) {
    event.preventDefault(); setBusy(true); setError("");
    try {
      let saved: any;
      if (editing) saved = await api.put(`${endpoint}/${editing.id}`, form);
      else saved = await api.post(endpoint, form);
      if (kind === "examination" && (answerKey || rubric)) {
        const materials = new FormData();
        if (answerKey) materials.set("answer_key", answerKey);
        if (rubric) materials.set("rubric", rubric);
        await api.post(`${endpoint}/${saved.id}/materials`, materials);
      }
      setOpen(false); await load();
    } catch (err) { setError(err instanceof Error ? err.message : "Save failed."); }
    finally { setBusy(false); }
  }

  async function remove(row: any) {
    if (!window.confirm(`Delete ${row.full_name || row.examination_name || row.id}?`)) return;
    try { await api.delete(`${endpoint}/${row.id}`); await load(); } catch (err) { setError(err instanceof Error ? err.message : "Delete failed."); }
  }

  const filtered = rows.filter(row => JSON.stringify(row).toLowerCase().includes(search.toLowerCase()));
  return <div className="page">
    <PageHeader title={title} subtitle={`Manage ${kind} records`} action={<button className="primary" onClick={create}><Plus />Add {kind}</button>} />
    {error && <div className="error">{error}</div>}
    <section className="panel">
      <div className="panel-head"><div className="search"><Search /><input value={search} onChange={e => setSearch(e.target.value)} placeholder={`Search ${kind}s...`} /></div></div>
      <div className="table-wrap"><table><thead><tr>{fields.slice(0, 5).map(([, label]) => <th key={label}>{label}</th>)}<th>Actions</th></tr></thead>
        <tbody>{filtered.length ? filtered.map(row => <tr key={row.id}>{fields.slice(0, 5).map(([key]) => <td key={key}>{row[key] ?? "—"}</td>)}<td className="actions"><button className="icon-button" onClick={() => edit(row)}>Edit</button><button className="icon-button danger" onClick={() => remove(row)}><Trash2 /></button></td></tr>) : <tr><td className="empty" colSpan={7}>No records found.</td></tr>}</tbody>
      </table></div>
    </section>
    {open && <div className="modal-backdrop"><form className="modal" onSubmit={submit}>
      <div className="modal-head"><h2>{editing ? `Edit ${kind}` : `Add ${kind}`}</h2><button type="button" className="icon-button" onClick={() => setOpen(false)}>×</button></div>
      <div className="form-grid">{fields.map(([key, label]) => <label key={key}>{label}
        {key === "description" ? <textarea value={form[key] || ""} onChange={e => setForm({ ...form, [key]: e.target.value })} /> :
          <input type={key === "examination_date" ? "date" : key === "maximum_marks" ? "number" : "text"}
            value={form[key] ?? ""} onChange={e => setForm({ ...form, [key]: e.target.value })}
            disabled={Boolean(editing && key === idField)} required={!["description"].includes(key)} />}
      </label>)}</div>
      {kind === "examination" && <div className="form-grid">
        <label>Answer key<input type="file" accept=".pdf,.docx,.txt,.md" onChange={e => setAnswerKey(e.target.files?.[0] || null)} /></label>
        <label>Marking rubric<input type="file" accept=".pdf,.docx,.txt,.md,.json" onChange={e => setRubric(e.target.files?.[0] || null)} /></label>
      </div>}
      <div className="modal-actions"><button type="button" className="secondary" onClick={() => setOpen(false)}>Cancel</button><button className="primary" disabled={busy}>{busy ? "Saving..." : "Save"}</button></div>
    </form></div>}
  </div>;
}

function AnswerSheets() {
  const [examinations, setExaminations] = useState<any[]>([]);
  const [students, setStudents] = useState<any[]>([]);
  const [sheets, setSheets] = useState<any[]>([]);
  const [form, setForm] = useState({ examination_id: "", student_id: "", semester_id: "", subject_id: "" });
  const [file, setFile] = useState<File | null>(null);
  const [error, setError] = useState("");

  async function load() {
    try {
      setExaminations(await api.get("/api/admin/examinations"));
      setStudents(await api.get("/api/admin/students"));
      setSheets(await api.get("/api/admin/answer-sheets"));
    } catch (err) { setError(err instanceof Error ? err.message : "Could not load data."); }
  }
  useEffect(() => { load(); }, []);

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (!file) { setError("Select an answer script PDF."); return; }
    const body = new FormData();
    Object.entries(form).forEach(([key, value]) => body.set(key, value));
    body.set("file", file);
    try { await api.post("/api/admin/answer-sheets", body); setFile(null); setError(""); await load(); }
    catch (err) { setError(err instanceof Error ? err.message : "Upload failed."); }
  }

  return <div className="page"><PageHeader title="Answer Sheet Management" subtitle="Upload and map scanned student scripts" />
    {error && <div className="error">{error}</div>}
    <section className="panel"><div className="panel-head"><h2>Upload answer sheet</h2></div>
      <form className="upload-form" onSubmit={submit}>
        <label>Examination<select value={form.examination_id} onChange={e => setForm({...form, examination_id:e.target.value})} required><option value="">Select examination</option>{examinations.map(x => <option key={x.id} value={x.id}>{x.examination_name}</option>)}</select></label>
        <label>Student<select value={form.student_id} onChange={e => setForm({...form, student_id:e.target.value})} required><option value="">Select student</option>{students.map(s => <option key={s.id} value={s.id}>{s.full_name} — {s.register_number}</option>)}</select></label>
        <label>Semester<input value={form.semester_id} onChange={e => setForm({...form, semester_id:e.target.value})} /></label>
        <label>Subject ID<input value={form.subject_id} onChange={e => setForm({...form, subject_id:e.target.value})} /></label>
        <label>Scanned PDF<input type="file" accept=".pdf,.png,.jpg,.jpeg,.webp,.bmp,.tif,.tiff" onChange={e => setFile(e.target.files?.[0] || null)} required /></label>
        <button className="primary">Upload and map</button>
      </form>
    </section>
    <section className="panel"><div className="panel-head"><h2>Uploaded answer sheets</h2></div><Table columns={["Answer Sheet ID","Student ID","Examination","Status"]} rows={sheets.map(s => [s.id,s.student_id,s.examination_id,s.assignment_status])} /></section>
  </div>;
}

function Allocations() {
  const [sheets, setSheets] = useState<any[]>([]);
  const [teachers, setTeachers] = useState<any[]>([]);
  const [selected, setSelected] = useState<string[]>([]);
  const [teacher, setTeacher] = useState("");
  const [error, setError] = useState("");
  async function load() {
    try { setSheets(await api.get("/api/admin/answer-sheets")); setTeachers(await api.get("/api/admin/teachers")); }
    catch (err) { setError(err instanceof Error ? err.message : "Could not load allocation data."); }
  }
  useEffect(() => { load(); }, []);
  async function allocate() {
    if (!teacher || selected.length === 0) { setError("Select a teacher and at least one answer sheet."); return; }
    if (!window.confirm(`Allocate ${selected.length} paper(s)?`)) return;
    try { await api.post("/api/admin/assignments", { teacher_id: teacher, answer_sheet_ids: selected }); setSelected([]); setError(""); await load(); }
    catch (err) { setError(err instanceof Error ? err.message : "Allocation failed."); }
  }
  return <div className="page"><PageHeader title="Teacher Allocation" subtitle="Assign answer sheets and monitor workload" />
    {error && <div className="error">{error}</div>}
    <section className="panel"><div className="allocation-controls"><label>Teacher<select value={teacher} onChange={e => setTeacher(e.target.value)}><option value="">Select teacher</option>{teachers.map(t => <option key={t.id} value={t.id}>{t.full_name} — {t.department}</option>)}</select></label><button className="primary" onClick={allocate}>Confirm allocation</button></div>
      <Table columns={["","Answer Sheet","Student","Examination","Status"]} rows={sheets.map(s => [<input type="checkbox" checked={selected.includes(s.id)} disabled={s.assignment_status==="assigned"} onChange={e => setSelected(v => e.target.checked ? [...v,s.id] : v.filter(id => id!==s.id))} />,s.id,s.student_id,s.examination_id,s.assignment_status])} />
    </section>
  </div>;
}

function Evaluations() {
  const [rows, setRows] = useState<any[]>([]);
  const [error, setError] = useState("");
  useEffect(() => { api.get("/api/admin/assignments").then(setRows).catch(err => setError(err.message)); }, []);
  return <div className="page"><PageHeader title="Evaluation Monitoring" subtitle="Track assigned paper progress" />{error && <div className="error">{error}</div>}
    <section className="panel"><Table columns={["Assignment ID","Student","Register Number","Examination","Subject","Teacher","Status","Assigned Date","Submitted"]} rows={rows.map(r => [r.id,r.student_name,r.register_number,r.examination_name,r.subject,r.teacher_name,r.status,r.assigned_at,r.submitted_at])} /></section>
  </div>;
}

function SettingsPage() {
  return <div className="page"><PageHeader title="Settings" subtitle="Application configuration" /><section className="panel"><div className="settings"><h2>Authentication</h2><p>Admin credentials are configured through backend environment variables.</p><code>EUNOMIA_ADMIN_USERNAME · EUNOMIA_ADMIN_PASSWORD · EUNOMIA_AUTH_SECRET</code></div></section></div>;
}

export default function App() {
  return <Routes>
    <Route path="/login" element={<Login />} />
    <Route path="/admin/*" element={<Protected><Layout /></Protected>} />
    <Route path="*" element={<Navigate to={getToken() ? "/admin" : "/login"} replace />} />
  </Routes>;
}
