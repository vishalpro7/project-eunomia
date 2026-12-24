import os
import re
from pathlib import Path
from typing import Dict, List, Optional

os.environ.setdefault("OMP_NUM_THREADS", "2")
os.environ.setdefault("MKL_NUM_THREADS", "2")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "2")

import cv2
import pymupdf
import torch
from dotenv import load_dotenv
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles

BASE_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = BASE_DIR.parent
FRONTEND_DIR = PROJECT_ROOT / "frontend"
EVALUATOR_DIR = FRONTEND_DIR / "evaluator"
UPLOAD_DIR = BASE_DIR / "uploads"
CROP_DIR = BASE_DIR / "crops"

load_dotenv(PROJECT_ROOT / ".env", override=True)
torch.set_num_threads(2)

from backend.evaluator import (  # noqa: E402
    SUPPORTED_SCRIPT_EXTS,
    FastApiVisionExtractor,
    LocalSemanticGrader,
    detect_question_id_from_text,
    load_page_bgr,
    read_answer_key_text,
    resolve_document,
    save_multi_crops,
    split_answer_key_into_rubrics,
)
from backend.schemas import (  # noqa: E402
    AnswerKeyUploadResponse,
    CropExtractRequest,
    CropExtractResponse,
    EvaluateRequest,
    EvaluateResponse,
    PageBoxInput,
    RubricItemInput,
)
from backend.teacher_pipeline.routes import router as teacher_router
from backend.app.api.routes.auth import router as auth_router
from backend.app.api.routes.admin import router as admin_router

UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
CROP_DIR.mkdir(parents=True, exist_ok=True)

app = FastAPI(title="EUNOMIA Semantic Rubric Grader")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(teacher_router)
app.include_router(auth_router)
app.include_router(admin_router)

STORED_RUBRICS: Dict[str, List[RubricItemInput]] = {}
grader: Optional[LocalSemanticGrader] = None
vision_extractor: Optional[FastApiVisionExtractor] = None


def get_grader() -> LocalSemanticGrader:
    global grader
    if grader is None:
        grader = LocalSemanticGrader()
    return grader


def get_vision_extractor() -> FastApiVisionExtractor:
    global vision_extractor
    if vision_extractor is None:
        vision_extractor = FastApiVisionExtractor()
    return vision_extractor


def list_available_files() -> List[str]:
    found = set()
    for folder in [PROJECT_ROOT, UPLOAD_DIR]:
        for p in folder.iterdir():
            if p.is_file() and p.suffix.lower() in SUPPORTED_SCRIPT_EXTS:
                found.add(p.name)
    return sorted(found)


@app.get("/api/health")
def health() -> dict:
    return {
        "status": "ok",
        "pdfs": list_available_files(),
        "stored_questions": sorted(STORED_RUBRICS.keys()),
    }


@app.post("/api/upload-pdf")
async def upload_pdf(
    file: UploadFile = File(...), question_hint: str = Form(default="")
) -> dict:
    if not file.filename:
        raise HTTPException(status_code=400, detail="Missing file.")
    safe_name = Path(file.filename).name
    ext = Path(safe_name).suffix.lower()
    if ext not in SUPPORTED_SCRIPT_EXTS:
        raise HTTPException(
            status_code=400,
            detail="Unsupported file format. Upload PDF, PNG, JPG, JPEG, WEBP, BMP, or TIFF.",
        )

    dest = UPLOAD_DIR / safe_name
    content = await file.read()
    dest.write_bytes(content)

    if ext == ".pdf":
        doc = pymupdf.open(str(dest))
        try:
            page_count = len(doc)
        finally:
            doc.close()
    else:
        page_count = 1

    return {
        "pdf_name": safe_name,
        "page_count": page_count,
        "question_hint": question_hint,
    }


@app.post("/api/upload-answer-key", response_model=AnswerKeyUploadResponse)
async def upload_answer_key(file: UploadFile = File(...)) -> AnswerKeyUploadResponse:
    if not file.filename:
        raise HTTPException(status_code=400, detail="Missing answer key file.")
    safe_name = Path(file.filename).name
    dest = UPLOAD_DIR / safe_name
    content = await file.read()
    dest.write_bytes(content)

    raw_text = read_answer_key_text(dest)
    parsed = split_answer_key_into_rubrics(raw_text)
    if not parsed:
        raise HTTPException(
            status_code=400,
            detail="Could not detect numbered questions (like '6.' or '18.') in the uploaded answer key.",
        )

    STORED_RUBRICS.clear()
    STORED_RUBRICS.update(parsed)

    return AnswerKeyUploadResponse(
        key_name=safe_name,
        questions_found=sorted(STORED_RUBRICS.keys()),
        rubrics_by_question=STORED_RUBRICS,
    )


@app.post("/api/load-answer-key", response_model=AnswerKeyUploadResponse)
def load_answer_key(key_name: str = "sample_answer_key.txt") -> AnswerKeyUploadResponse:
    safe_name = Path(key_name).name
    key_path = PROJECT_ROOT / safe_name
    if not key_path.exists():
        key_path = UPLOAD_DIR / safe_name
    if not key_path.exists():
        raise HTTPException(status_code=404, detail="Answer key file not found.")

    raw_text = read_answer_key_text(key_path)
    parsed = split_answer_key_into_rubrics(raw_text)
    if not parsed:
        raise HTTPException(status_code=400, detail="Could not detect numbered questions in the answer key.")

    STORED_RUBRICS.clear()
    STORED_RUBRICS.update(parsed)
    return AnswerKeyUploadResponse(
        key_name=safe_name,
        questions_found=sorted(STORED_RUBRICS.keys()),
        rubrics_by_question=STORED_RUBRICS,
    )


@app.get("/api/rubric/{question_id}", response_model=List[RubricItemInput])
def get_question_rubric(question_id: str) -> List[RubricItemInput]:
    qid = question_id.strip().lower()
    if qid in STORED_RUBRICS:
        return STORED_RUBRICS[qid]
    num_match = re.match(r"^(\d+)", qid)
    if num_match and num_match.group(1) in STORED_RUBRICS:
        return STORED_RUBRICS[num_match.group(1)]
    return []


@app.get("/api/pdf-page")
def get_pdf_page(pdf_name: str, page_number: int = 1, dpi: int = 150) -> Response:
    doc_path = resolve_document(pdf_name, UPLOAD_DIR, PROJECT_ROOT)
    page_bgr = load_page_bgr(doc_path, page_number, dpi=dpi)
    ok, buf = cv2.imencode(".png", page_bgr)
    if not ok:
        raise HTTPException(status_code=500, detail="Failed to render page image.")
    return Response(content=buf.tobytes(), media_type="image/png")


@app.get("/api/crops/{crop_name}")
def get_crop_image(crop_name: str) -> FileResponse:
    safe_name = Path(crop_name).name
    crop_path = CROP_DIR / safe_name
    if not crop_path.exists():
        raise HTTPException(status_code=404, detail="Crop image not found.")
    return FileResponse(str(crop_path), media_type="image/png")


@app.post("/api/extract-crop-text", response_model=CropExtractResponse)
def extract_crop_text(req: CropExtractRequest) -> CropExtractResponse:
    target_boxes = (
        req.boxes
        if req.boxes and len(req.boxes) > 0
        else [PageBoxInput(page_number=req.page_number, box_norm=req.box_norm)]
    )
    crops, crop_url = save_multi_crops(
        req.pdf_name, req.question_id, target_boxes, UPLOAD_DIR, PROJECT_ROOT, CROP_DIR
    )
    text, line_count, conf = get_vision_extractor().extract_many(crops)
    detected_qid = detect_question_id_from_text(text)
    resolved_qid = detected_qid if detected_qid else req.question_id

    return CropExtractResponse(
        question_id=resolved_qid,
        detected_question_id=detected_qid,
        page_number=target_boxes[0].page_number,
        crop_image_url=crop_url,
        extracted_text=text,
        line_count=line_count,
        confidence=conf,
    )


@app.post("/api/evaluate-question", response_model=EvaluateResponse)
def evaluate_question(req: EvaluateRequest) -> EvaluateResponse:
    target_boxes = (
        req.boxes
        if req.boxes and len(req.boxes) > 0
        else [PageBoxInput(page_number=req.page_number, box_norm=req.box_norm)]
    )
    _, crop_url = save_multi_crops(
        req.pdf_name, req.question_id, target_boxes, UPLOAD_DIR, PROJECT_ROOT, CROP_DIR
    )
    total_marks, max_marks, item_scores = get_grader().grade(
        req.student_text, req.rubric
    )

    return EvaluateResponse(
        question_id=req.question_id,
        page_number=target_boxes[0].page_number,
        crop_image_url=crop_url,
        total_marks=total_marks,
        max_marks=max_marks,
        items=item_scores,
    )


if EVALUATOR_DIR.exists():
    app.mount("/evaluator", StaticFiles(directory=str(EVALUATOR_DIR), html=True), name="evaluator")
TEACHER_DIR = FRONTEND_DIR / "teacher"
if TEACHER_DIR.exists():
    app.mount("/teacher", StaticFiles(directory=str(TEACHER_DIR), html=True), name="teacher")
REACT_DIST_DIR = FRONTEND_DIR / "dist"
if REACT_DIST_DIR.exists():
    app.mount("/", StaticFiles(directory=str(REACT_DIST_DIR), html=True), name="frontend")
elif FRONTEND_DIR.exists():
    app.mount("/", StaticFiles(directory=str(FRONTEND_DIR), html=True), name="frontend")