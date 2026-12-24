from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional
from uuid import uuid4

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile

from backend.app.core.config import DATA_DIR, STORAGE_DIR, UPLOAD_DIR
from backend.app.core.security import require_admin
from backend.app.repositories.json_repository import JsonRepository


router = APIRouter(prefix="/api/admin", tags=["admin"], dependencies=[Depends(require_admin)])

students = JsonRepository(DATA_DIR / "students.json")
teachers = JsonRepository(DATA_DIR / "teachers.json")
examinations = JsonRepository(DATA_DIR / "examinations.json")
answer_sheets = JsonRepository(DATA_DIR / "answer_sheets.json")
assignments = JsonRepository(DATA_DIR / "assignments.json")
evaluations = JsonRepository(DATA_DIR / "evaluations.json")

for folder in ("answer_scripts", "answer_keys", "rubrics", "evaluated_scripts"):
    (STORAGE_DIR / folder).mkdir(parents=True, exist_ok=True)


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def unique_id(prefix: str, existing: List[Dict]) -> str:
    while True:
        candidate = f"{prefix}-{uuid4().hex[:8].upper()}"
        if all(record.get("id") != candidate for record in existing):
            return candidate


def assignment_id() -> str:
    year = datetime.now().year
    sequence = len(assignments.list()) + 1
    while True:
        candidate = f"EUN-{year}-SEM-{sequence:04d}"
        if not assignments.get(candidate):
            return candidate
        sequence += 1


def require_unique(repo: JsonRepository, field: str, value: str, exclude_id: Optional[str] = None) -> None:
    if any(record.get(field) == value and record.get("id") != exclude_id for record in repo.list()):
        raise HTTPException(status_code=409, detail=f"{field.replace('_', ' ').title()} already exists.")


@router.get("/students")
def list_students() -> List[Dict]:
    return students.list()


@router.post("/students")
def create_student(payload: Dict) -> Dict:
    required = ("register_number", "full_name", "email", "department", "semester", "academic_year")
    missing = [field for field in required if not str(payload.get(field, "")).strip()]
    if missing:
        raise HTTPException(status_code=422, detail=f"Missing fields: {', '.join(missing)}")
    record_id = str(payload.get("student_id") or payload.get("id") or "").strip()
    if not record_id:
        record_id = unique_id("STU", students.list())
    require_unique(students, "id", record_id)
    require_unique(students, "register_number", str(payload["register_number"]).strip())
    record = {**payload, "id": record_id, "created_at": now(), "updated_at": now()}
    return students.create(record)


@router.put("/students/{record_id}")
def update_student(record_id: str, payload: Dict) -> Dict:
    if not students.get(record_id):
        raise HTTPException(status_code=404, detail="Student not found.")
    if payload.get("register_number"):
        require_unique(students, "register_number", str(payload["register_number"]), record_id)
    updated = students.update(record_id, {**payload, "updated_at": now()})
    return updated or payload


@router.delete("/students/{record_id}")
def delete_student(record_id: str) -> Dict:
    if not students.delete(record_id):
        raise HTTPException(status_code=404, detail="Student not found.")
    return {"deleted": True}


@router.get("/teachers")
def list_teachers() -> List[Dict]:
    return teachers.list()


@router.post("/teachers")
def create_teacher(payload: Dict) -> Dict:
    record_id = str(payload.get("teacher_id") or payload.get("id") or "").strip()
    if not record_id:
        record_id = unique_id("TCH", teachers.list())
    require_unique(teachers, "id", record_id)
    require_unique(teachers, "email", str(payload.get("email", "")).strip())
    record = {**payload, "id": record_id, "created_at": now(), "updated_at": now()}
    return teachers.create(record)


@router.put("/teachers/{record_id}")
def update_teacher(record_id: str, payload: Dict) -> Dict:
    if not teachers.get(record_id):
        raise HTTPException(status_code=404, detail="Teacher not found.")
    if payload.get("email"):
        require_unique(teachers, "email", str(payload["email"]), record_id)
    updated = teachers.update(record_id, {**payload, "updated_at": now()})
    return updated or payload


@router.delete("/teachers/{record_id}")
def delete_teacher(record_id: str) -> Dict:
    if not teachers.delete(record_id):
        raise HTTPException(status_code=404, detail="Teacher not found.")
    return {"deleted": True}


@router.get("/examinations")
def list_examinations() -> List[Dict]:
    return examinations.list()


@router.post("/examinations")
def create_examination(payload: Dict) -> Dict:
    record_id = str(payload.get("examination_id") or payload.get("id") or "").strip()
    if not record_id:
        record_id = unique_id("EXM", examinations.list())
    require_unique(examinations, "id", record_id)
    record = {**payload, "id": record_id, "created_at": now(), "updated_at": now()}
    return examinations.create(record)


@router.put("/examinations/{record_id}")
def update_examination(record_id: str, payload: Dict) -> Dict:
    if not examinations.get(record_id):
        raise HTTPException(status_code=404, detail="Examination not found.")
    return examinations.update(record_id, {**payload, "updated_at": now()}) or payload


@router.delete("/examinations/{record_id}")
def delete_examination(record_id: str) -> Dict:
    if not examinations.delete(record_id):
        raise HTTPException(status_code=404, detail="Examination not found.")
    return {"deleted": True}


@router.post("/examinations/{record_id}/materials")
async def upload_examination_material(
    record_id: str,
    answer_key: Optional[UploadFile] = File(default=None),
    rubric: Optional[UploadFile] = File(default=None),
) -> Dict:
    examination = examinations.get(record_id)
    if not examination:
        raise HTTPException(status_code=404, detail="Examination not found.")
    changes: Dict = {"updated_at": now()}

    for kind, upload in (("answer_key", answer_key), ("rubric", rubric)):
        if upload is None:
            continue
        safe_name = Path(upload.filename or "").name
        if not safe_name:
            raise HTTPException(status_code=400, detail=f"Missing {kind} filename.")
        allowed = {".pdf", ".docx", ".txt", ".md"}
        if kind == "rubric":
            allowed = {".pdf", ".docx", ".txt", ".md", ".json"}
        ext = Path(safe_name).suffix.lower()
        if ext not in allowed:
            raise HTTPException(status_code=400, detail=f"Unsupported {kind} file type.")
        folder = "answer_keys" if kind == "answer_key" else "rubrics"
        stored_name = f"{record_id}_{uuid4().hex[:8]}{ext}"
        dest = STORAGE_DIR / folder / stored_name
        dest.write_bytes(await upload.read())
        UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
        (UPLOAD_DIR / stored_name).write_bytes(await upload.read() if False else dest.read_bytes())
        changes[kind] = {"id": f"{kind.upper()}-{uuid4().hex[:8].upper()}", "file_name": stored_name}

    return examinations.update(record_id, changes) or examination


@router.get("/answer-sheets")
def list_answer_sheets() -> List[Dict]:
    return answer_sheets.list()


@router.post("/answer-sheets")
async def upload_answer_sheet(
    examination_id: str = Form(...),
    student_id: str = Form(...),
    semester_id: str = Form(default=""),
    subject_id: str = Form(default=""),
    file: UploadFile = File(...),
) -> Dict:
    if not examinations.get(examination_id):
        raise HTTPException(status_code=404, detail="Examination not found.")
    if not students.get(student_id):
        raise HTTPException(status_code=404, detail="Student not found.")
    safe_name = Path(file.filename or "").name
    ext = Path(safe_name).suffix.lower()
    if ext not in {".pdf", ".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff"}:
        raise HTTPException(status_code=400, detail="Unsupported answer script file type.")
    if any(record.get("student_id") == student_id and record.get("examination_id") == examination_id for record in answer_sheets.list()):
        raise HTTPException(status_code=409, detail="This student already has an answer sheet for the examination.")

    sheet_id = unique_id("ANS", answer_sheets.list())
    stored_name = f"{sheet_id}{ext}"
    dest = STORAGE_DIR / "answer_scripts" / stored_name
    dest.write_bytes(await file.read())
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    (UPLOAD_DIR / stored_name).write_bytes(dest.read_bytes())
    record = {
        "id": sheet_id,
        "student_id": student_id,
        "examination_id": examination_id,
        "semester_id": semester_id,
        "subject_id": subject_id,
        "original_file": stored_name,
        "upload_timestamp": now(),
        "assignment_status": "unassigned",
    }
    return answer_sheets.create(record)


@router.get("/assignments")
def list_assignments() -> List[Dict]:
    result = []
    for assignment in assignments.list():
        student = students.get(assignment.get("student_id", ""))
        examination = examinations.get(assignment.get("examination_id", ""))
        teacher = teachers.get(assignment.get("teacher_id", "")) if assignment.get("teacher_id") else None
        sheet = answer_sheets.get(assignment.get("answer_sheet_id", ""))
        result.append({
            **assignment,
            "student_name": student.get("full_name") if student else "",
            "register_number": student.get("register_number") if student else "",
            "examination_name": examination.get("examination_name") if examination else "",
            "subject": examination.get("subject") if examination else "",
            "teacher_name": teacher.get("full_name") if teacher else "",
            "original_answer_sheet": sheet.get("original_file") if sheet else "",
            "answer_key": examination.get("answer_key", {}).get("file_name") if examination else "",
        })
    return result


@router.post("/assignments")
def create_assignments(payload: Dict) -> Dict:
    answer_sheet_ids = payload.get("answer_sheet_ids") or []
    teacher_id = str(payload.get("teacher_id") or "").strip()
    if not answer_sheet_ids:
        raise HTTPException(status_code=422, detail="Select at least one answer sheet.")
    if not teachers.get(teacher_id):
        raise HTTPException(status_code=404, detail="Teacher not found.")

    created = []
    for sheet_id in answer_sheet_ids:
        sheet = answer_sheets.get(str(sheet_id))
        if not sheet:
            raise HTTPException(status_code=404, detail=f"Answer sheet {sheet_id} not found.")
        if sheet.get("assignment_status") == "assigned":
            raise HTTPException(status_code=409, detail=f"Answer sheet {sheet_id} is already assigned.")
        student = students.get(sheet["student_id"])
        if not student:
            raise HTTPException(status_code=404, detail="Mapped student not found.")
        assignment_id_value = assignment_id()
        record = {
            "id": assignment_id_value,
            "student_id": sheet["student_id"],
            "student_name": student["full_name"],
            "teacher_id": teacher_id,
            "examination_id": sheet["examination_id"],
            "semester_id": sheet.get("semester_id", ""),
            "subject_id": sheet.get("subject_id", ""),
            "answer_sheet_id": sheet_id,
            "answer_key_id": "",
            "rubric_id": "",
            "status": "Pending",
            "created_at": now(),
            "assigned_at": now(),
            "submitted_at": None,
            "evaluation": None,
        }
        created.append(assignments.create(record))
        answer_sheets.update(sheet_id, {"assignment_status": "assigned", "assigned_teacher_id": teacher_id, "assigned_at": now()})
    return {"created": created}


@router.post("/assignments/{record_id}/reassign")
def reassign_assignment(record_id: str, payload: Dict) -> Dict:
    assignment = assignments.get(record_id)
    if not assignment:
        raise HTTPException(status_code=404, detail="Assignment not found.")
    if assignment.get("status") in {"Submitted", "Evaluated"}:
        raise HTTPException(status_code=409, detail="Submitted assignments cannot be reassigned.")
    teacher_id = str(payload.get("teacher_id") or "")
    if not teachers.get(teacher_id):
        raise HTTPException(status_code=404, detail="Teacher not found.")
    return assignments.update(record_id, {"teacher_id": teacher_id, "assigned_at": now(), "reassigned_at": now()}) or assignment


@router.get("/evaluations")
def list_evaluations() -> List[Dict]:
    return evaluations.list()


@router.get("/dashboard")
def dashboard() -> Dict:
    assignment_rows = list_assignments()
    status_counts = {status: 0 for status in ("Pending", "In Progress", "Evaluated", "Submitted")}
    for assignment in assignment_rows:
        status = assignment.get("status", "Pending")
        if status in status_counts:
            status_counts[status] += 1
    return {
        "total_students": len(students.list()),
        "total_teachers": len(teachers.list()),
        "total_examinations": len(examinations.list()),
        "total_answer_sheets": len(answer_sheets.list()),
        "assigned_papers": len(assignment_rows),
        "pending_evaluations": status_counts["Pending"],
        "in_progress_evaluations": status_counts["In Progress"],
        "completed_evaluations": status_counts["Evaluated"] + status_counts["Submitted"],
        "recent_examinations": examinations.list()[-5:][::-1],
        "recent_allocations": assignment_rows[-5:][::-1],
        "teacher_workload": [
            {
                "teacher_id": teacher["id"],
                "teacher_name": teacher.get("full_name", ""),
                "assigned": sum(1 for row in assignment_rows if row.get("teacher_id") == teacher["id"]),
                "completed": sum(1 for row in assignment_rows if row.get("teacher_id") == teacher["id"] and row.get("status") in {"Evaluated", "Submitted"}),
            }
            for teacher in teachers.list()
        ],
    }
