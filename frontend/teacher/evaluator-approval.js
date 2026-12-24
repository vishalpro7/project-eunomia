(function () {
  "use strict";

  const params = new URLSearchParams(window.location.search);
  if (params.get("teacher") !== "1") return;

  const storageKey = "eunomia.teacher.results.v1";
  const paperId = params.get("paper") || "unallocated";
  const pdfName = params.get("pdf") || "";
  const answerKeyName = params.get("key") || "sample_answer_key.txt";
  let requiredQuestions = [];
  let currentResult = null;

  function readState() {
    try { return JSON.parse(localStorage.getItem(storageKey)) || {}; }
    catch (_) { return {}; }
  }

  function writeState(state) {
    localStorage.setItem(storageKey, JSON.stringify(state));
  }

  function paperState() {
    const state = readState();
    if (!state[paperId]) {
      state[paperId] = { status: "in_progress", questions: {}, submittedAt: null };
      writeState(state);
    }
    return state[paperId];
  }

  function waitForEvaluator() {
    const select = document.getElementById("pdfSelect");
    if (!select) {
      setTimeout(waitForEvaluator, 100);
      return;
    }

    const interval = setInterval(async () => {
      if (select.options.length === 0) return;
      clearInterval(interval);

      if (pdfName) {
        const option = Array.from(select.options).find((item) => item.value === pdfName);
        if (option) {
          select.value = pdfName;
          select.dispatchEvent(new Event("change"));
        }
      }

      try {
        const response = await fetch(`/api/load-answer-key?key_name=${encodeURIComponent(answerKeyName)}`, { method: "POST" });
        if (!response.ok) return;
        const data = await response.json();
        requiredQuestions = (data.questions_found || []).map((qid) => String(qid)).filter((qid) => !qid.endsWith("a"));
        if (requiredQuestions.length > 0) {
          const loadKey = document.getElementById("loadKeyBtn");
          const questionId = document.getElementById("questionId");
          if (questionId && data.rubrics_by_question) {
            const preferred = requiredQuestions.find((qid) => data.rubrics_by_question[qid]);
            if (preferred) questionId.value = preferred;
          }
          if (loadKey) loadKey.click();
        }
      } catch (_) {}
    }, 100);
  }

  function escapeText(value) {
    return String(value == null ? "" : value)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function recordAiResult(data) {
    currentResult = data;
    const qid = String(data.question_id);
    const state = readState();
    const paper = state[paperId] || paperState();
    const existing = paper.questions[qid] || {};
    existing.ai_marks = data.total_marks;
    existing.ai_max_marks = data.max_marks;
    existing.ai_explanation = (data.items || []).map((item) =>
      `${item.item_id}: ${item.status} (${item.awarded_marks}/${item.max_marks})`
    ).join("; ");
    paper.questions[qid] = existing;
    paper.status = "in_progress";
    state[paperId] = paper;
    writeState(state);
    renderApproval(data);
  }

  function renderApproval(data) {
    const resultBox = document.getElementById("evalResult");
    if (!resultBox) return;

    const qid = String(data.question_id);
    const paper = paperState();
    const existing = paper.questions[qid] || {};
    const aiMarks = data.total_marks;
    const teacherMarks = existing.teacher_marks ?? aiMarks;
    const reason = existing.reason || "";

    const panel = document.createElement("div");
    panel.className = "teacher-approval";
    panel.style.cssText = "margin-top:12px;border-top:1px solid #334155;padding-top:12px;";
    panel.innerHTML = `
      <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;">
        <strong>Teacher approval</strong>
        <span style="color:#94a3b8;font-size:12px;">AI: ${escapeText(aiMarks)} / ${escapeText(data.max_marks)}</span>
      </div>
      <div style="display:grid;grid-template-columns:110px 1fr;gap:8px;">
        <input id="teacherApprovedMarks" type="number" min="0" max="${escapeText(data.max_marks)}" step="0.5" value="${escapeText(teacherMarks)}" />
        <button id="approveAiMarks" type="button" class="btn-secondary">Approve AI marks</button>
      </div>
      <div id="teacherReductionReason" style="display:${teacherMarks < aiMarks ? "block" : "none"};margin-top:8px;">
        <textarea id="teacherReasonText" placeholder="Required: explain why the teacher mark is lower than the AI mark." style="width:100%;min-height:62px;">${escapeText(reason)}</textarea>
      </div>
      <div id="teacherSaveStatus" class="status-text" style="margin-top:7px;"></div>
      <div style="display:flex;gap:8px;margin-top:8px;">
        <button id="saveTeacherResult" type="button">Save Teacher Marks</button>
        <button id="reviewTeacherResults" type="button" class="btn-secondary">Review All Marks</button>
        <button id="submitTeacherPaper" type="button" class="btn-secondary" disabled>Submit Paper</button>
      </div>
    `;
    resultBox.appendChild(panel);

    const markInput = panel.querySelector("#teacherApprovedMarks");
    const reasonBox = panel.querySelector("#teacherReductionReason");
    markInput.addEventListener("input", () => {
      const marks = Number(markInput.value);
      reasonBox.style.display = marks < aiMarks ? "block" : "none";
      updateSubmitButton();
    });

    panel.querySelector("#approveAiMarks").addEventListener("click", () => {
      markInput.value = aiMarks;
      reasonBox.style.display = "none";
      updateSubmitButton();
    });

    panel.querySelector("#saveTeacherResult").addEventListener("click", saveTeacherResult);
    panel.querySelector("#reviewTeacherResults").addEventListener("click", reviewResults);
    panel.querySelector("#submitTeacherPaper").addEventListener("click", submitPaper);
    updateSubmitButton();
  }

  function saveTeacherResult() {
    if (!currentResult) return;
    const qid = String(currentResult.question_id);
    const markInput = document.getElementById("teacherApprovedMarks");
    const reasonInput = document.getElementById("teacherReasonText");
    const teacherMarks = Number(markInput.value);

    if (!Number.isFinite(teacherMarks) || teacherMarks < 0 || teacherMarks > currentResult.max_marks) {
      document.getElementById("teacherSaveStatus").textContent = `Enter a mark from 0 to ${currentResult.max_marks}.`;
      return;
    }
    if (teacherMarks < currentResult.total_marks && !reasonInput.value.trim()) {
      document.getElementById("teacherSaveStatus").textContent = "A reason is required when reducing the AI-suggested mark.";
      reasonInput.focus();
      return;
    }

    const state = readState();
    const paper = state[paperId] || paperState();
    paper.status = "in_progress";
    paper.original_answer_sheet = pdfName;
    paper.answer_key = answerKeyName;
    paper.questions[qid] = {
      ...paper.questions[qid],
      question_id: qid,
      ai_marks: currentResult.total_marks,
      ai_max_marks: currentResult.max_marks,
      teacher_marks: teacherMarks,
      reason: teacherMarks < currentResult.total_marks ? reasonInput.value.trim() : "",
      validated: true
    };
    state[paperId] = paper;
    writeState(state);
    document.getElementById("teacherSaveStatus").textContent = `Saved: teacher approved ${teacherMarks}/${currentResult.max_marks}.`;
    updateSubmitButton();
  }

  function evaluatedCount() {
    const paper = readState()[paperId] || paperState();
    return Object.values(paper.questions || {}).filter((question) => question.validated).length;
  }

  function allRequiredQuestionsValidated() {
    if (requiredQuestions.length === 0) return false;
    const paper = readState()[paperId] || paperState();
    return requiredQuestions.every((qid) => paper.questions[qid]?.validated);
  }

  function updateSubmitButton() {
    const submit = document.getElementById("submitTeacherPaper");
    if (!submit) return;
    submit.disabled = !allRequiredQuestionsValidated();
    submit.title = allRequiredQuestionsValidated()
      ? "Submit completed evaluation"
      : `Evaluate and validate ${evaluatedCount()} of ${requiredQuestions.length || "all"} questions`;
  }

  function reviewResults() {
    const paper = readState()[paperId] || paperState();
    const rows = Object.values(paper.questions || {}).filter((q) => q.validated);
    if (rows.length === 0) {
      alert("No teacher-approved questions have been saved yet.");
      return;
    }
    const total = rows.reduce((sum, q) => sum + Number(q.teacher_marks || 0), 0);
    const summary = rows.map((q) => `Q${q.question_id}: AI ${q.ai_marks}/${q.ai_max_marks}, Teacher ${q.teacher_marks}/${q.ai_max_marks}${q.reason ? ` — Reason: ${q.reason}` : ""}`).join("\n");
    alert(`Final evaluation review\n\n${summary}\n\nFinal saved total: ${total}`);
  }

  async function submitPaper() {
    if (!allRequiredQuestionsValidated()) {
      alert("All assigned questions must be evaluated and validated before submission.");
      return;
    }
    const paper = readState()[paperId] || paperState();
    const questions = Object.values(paper.questions).filter((q) => q.validated);
    const finalTotal = questions.reduce((sum, q) => sum + Number(q.teacher_marks || 0), 0);
    const submission = {
      paper_id: paperId,
      original_answer_sheet: pdfName,
      answer_key: answerKeyName,
      questions,
      final_total_marks: finalTotal,
      submitted_at: new Date().toISOString()
    };

    try {
      const response = await fetch(`/api/teacher/papers/${encodeURIComponent(paperId)}/submit`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(submission)
      });
      if (!response.ok) throw new Error("Submission failed.");
    } catch (_) {}

    paper.status = "completed";
    paper.submittedAt = submission.submitted_at;
    paper.final_total_marks = finalTotal;
    paper.original_answer_sheet = pdfName;
    paper.answer_key = answerKeyName;
    const state = readState();
    state[paperId] = paper;
    writeState(state);
    alert("Evaluation submitted successfully.");
  }

  window.TeacherApproval = { recordAiResult, waitForEvaluator };
  waitForEvaluator();
})();
