const STORAGE = "eunomia.teacher.results.v1";
let papers = [];

function readResults() {
  try { return JSON.parse(localStorage.getItem(STORAGE) || "{}"); }
  catch (_) { return {}; }
}

function label(status) {
  return status === "completed" ? "Completed" : status === "in_progress" ? "In progress" : "Pending";
}

async function loadPapers() {
  try {
    const response = await fetch("/api/teacher/papers");
    if (response.ok) papers = await response.json();
  } catch (_) {}
  render();
}

function render() {
  const results = readResults();
  const mapped = papers.map(paper => ({
    id: paper.id,
    student: paper.student_name || "Student",
    roll: paper.register_number || "",
    subject: paper.subject || paper.subject_id || "Subject",
    exam: paper.examination_name || paper.examination_id,
    pdf: paper.original_answer_sheet || "",
    answerKey: paper.answer_key || "sample_answer_key.txt",
    status: paper.status === "Submitted" || paper.status === "Evaluated" ? "completed" : paper.status === "In Progress" ? "in_progress" : "not_started",
  }));
  const counts = { not_started: 0, in_progress: 0, completed: 0 };
  mapped.forEach(paper => counts[paper.status]++);
  document.getElementById("allocatedCount").textContent = mapped.length;
  document.getElementById("pendingCount").textContent = counts.not_started;
  document.getElementById("progressCount").textContent = counts.in_progress;
  document.getElementById("completedCount").textContent = counts.completed;
  const search = document.getElementById("searchInput").value.trim().toLowerCase();
  const filter = document.getElementById("statusFilter").value;
  const rows = mapped.filter(paper =>
    (filter === "all" || paper.status === filter) &&
    (!search || `${paper.student} ${paper.roll} ${paper.subject} ${paper.id}`.toLowerCase().includes(search))
  );
  const paperList = document.getElementById("paperList");
  paperList.innerHTML = rows.length ? rows.map(paper => {
    const initials = paper.student.split(" ").map(name => name[0]).join("");
    return `<article class="paper-row" data-id="${paper.id}">
      <div class="paper-name"><span class="paper-avatar">${initials}</span><div><strong>${paper.student}</strong><small>${paper.roll} · ${paper.id}</small></div></div>
      <div class="subject">${paper.subject}<br><small>${paper.exam}</small></div>
      <span class="status ${paper.status}">${label(paper.status)}</span>
      <strong>${Object.keys(results[paper.id]?.questions || {}).length} evaluated</strong>
      <span class="open">${paper.status === "completed" ? "View" : "Evaluate"} →</span>
    </article>`;
  }).join("") : `<div class="empty">No answer sheets match this filter.</div>`;
  document.querySelectorAll(".paper-row").forEach(row => row.addEventListener("click", () => {
    const paper = mapped.find(item => item.id === row.dataset.id);
    if (!paper) return;
    fetch(`/api/teacher/papers/${encodeURIComponent(paper.id)}/start`, { method: "POST" }).catch(() => {});
    location.href = `/evaluator/?teacher=1&paper=${encodeURIComponent(paper.id)}&pdf=${encodeURIComponent(paper.pdf)}&key=${encodeURIComponent(paper.answerKey)}`;
  }));
}

document.getElementById("searchInput").addEventListener("input", render);
document.getElementById("statusFilter").addEventListener("change", render);
document.getElementById("completedNav").addEventListener("click", () => {
  document.getElementById("statusFilter").value = "completed";
  render();
});
document.getElementById("teacherLogout").addEventListener("click", () => {
  localStorage.removeItem("eunomia_teacher_token");
  localStorage.removeItem("eunomia_role");
  location.href = "/";
});
loadPapers();
