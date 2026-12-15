import os
import re
import time
from pathlib import Path
from typing import Dict, List, Optional

import cv2
import numpy as np
import pymupdf
import torch
from fastapi import HTTPException
from rapidocr_onnxruntime import RapidOCR
from sentence_transformers import SentenceTransformer

from backend.schemas import PageBoxInput, RubricItemInput, RubricItemScore

try:
    from google import genai
    from google.genai import types
except ImportError:
    genai = None  # type: ignore
    types = None  # type: ignore

try:
    import docx  # type: ignore
except ImportError:
    docx = None

SUPPORTED_SCRIPT_EXTS = {
    ".pdf",
    ".png",
    ".jpg",
    ".jpeg",
    ".webp",
    ".bmp",
    ".tif",
    ".tiff",
}

VISION_OCR_MODEL = os.getenv("EUNOMIA_OCR_MODEL", "gemini-2.5-flash-lite")


def detect_question_id_from_text(text: str) -> Optional[str]:
    """
    Detects leading question numbers written by students in the selected crop,
    such as '18.', 'Q18', 'Q.No 6(a)', 'Ans 12b)', '18 i)', or '6)'.
    """
    if not text or not text.strip():
        return None

    first_lines = [ln.strip() for ln in text.strip().splitlines() if ln.strip()][:3]
    header_chunk = " ".join(first_lines)

    patterns = [
        # e.g. Q.No 18(a), Q 18a, Ans. 18, Question 6(i)
        r"^(?:q(?:uestion)?\.?\s*(?:no\.?)?|ans(?:wer)?\.?)\s*[:\-]?\s*(\d{1,3})\s*(?:\(?([a-z]|i{1,3}|iv|v)\)?)?",
        # e.g. 18(a). or 18. or 18) or 18a)
        r"^[\(\[]?(\d{1,3})\s*(?:\(?([a-z]|i{1,3}|iv|v)\)?)?\s*[\.\)\]:\-]",
        # e.g. standalone number on first line like "18"
        r"^(\d{1,3})$",
    ]

    for pat in patterns:
        m = re.match(pat, header_chunk, flags=re.IGNORECASE)
        if m:
            num = m.group(1)
            sub = m.group(2).lower() if (m.lastindex and m.lastindex >= 2 and m.group(2)) else ""
            return f"{num}{sub}"
    return None


def read_answer_key_text(file_path: Path) -> str:
    ext = file_path.suffix.lower()
    if ext in {".txt", ".md"}:
        return file_path.read_text(encoding="utf-8", errors="ignore")
    if ext == ".pdf":
        doc = pymupdf.open(str(file_path))
        try:
            return "\n".join(page.get_text("text") for page in doc)
        finally:
            doc.close()
    if ext == ".docx":
        if docx is None:
            raise HTTPException(
                status_code=400,
                detail="python-docx is not installed. Run 'pip install python-docx' or upload a .pdf/.txt file.",
            )
        document = docx.Document(str(file_path))
        parts: List[str] = [p.text for p in document.paragraphs if p.text.strip()]
        for table in document.tables:
            for row in table.rows:
                row_cells = [c.text.strip() for c in row.cells if c.text.strip()]
                if row_cells:
                    parts.append(" | ".join(row_cells))
        return "\n".join(parts)
    raise HTTPException(
        status_code=400,
        detail="Unsupported answer key format. Use .pdf, .docx, .txt, or .md.",
    )


def split_answer_key_into_rubrics(raw_text: str) -> Dict[str, List[RubricItemInput]]:
    cleaned = re.sub(r"\r\n?", "\n", raw_text)
    cleaned = re.sub(r"^\s*-\s*\d+\s*-\s*$", "", cleaned, flags=re.MULTILINE)
    skip_patterns = [
        r"^SRI RAMAKRISHNA ENGINEERING COLLEGE",
        r"^AUTONOMOUS EXAMINATIONS",
        r"^B\.E\s*/\s*B\.TECH",
        r"^SEMESTER\s+_+",
        r"^SUBJECT CODE",
        r"^Answer ALL questions",
        r"^Duration:\s*\d+\s*Hours",
        r"^PART\s*[–-]\s*[ABC]",
        r"^\[Answer any FIVE Questions\]",
        r"^\*+$",
    ]
    lines = []
    for line in cleaned.split("\n"):
        s = line.strip()
        if not s:
            lines.append("")
            continue
        if any(re.match(pat, s, flags=re.IGNORECASE) for pat in skip_patterns):
            continue
        lines.append(s)
    text = "\n".join(lines)

    q_pattern = re.compile(r"(?m)^(?:Q\.?\s*)?(\d{1,3})[\.\)]\s+(.*?)(?=^(?:Q\.?\s*)?\d{1,3}[\.\)]\s+|\Z)", re.DOTALL | re.IGNORECASE)
    matches = list(q_pattern.finditer(text))
    rubrics_map: Dict[str, List[RubricItemInput]] = {}

    for m in matches:
        q_num = m.group(1).strip()
        body = m.group(2).strip()
        q_int = int(q_num)
        part_default_marks = (
            1.0 if 1 <= q_int <= 5 else (3.0 if 6 <= q_int <= 10 else 10.0)
        )

        sub_splits = list(
            re.finditer(
                r"(?m)^\s*\(?([a-d]|i{1,3}|iv|v)\)\s+(.*?)(?=^\s*\(?(?:[a-d]|i{1,3}|iv|v)\)\s+|\Z)",
                body,
                re.DOTALL | re.IGNORECASE,
            )
        )
        segments: List[tuple[str, str]] = []
        if sub_splits:
            for sm in sub_splits:
                sub_label = sm.group(1).strip().lower()
                sub_body = sm.group(2).strip()
                segments.append((f"{q_num}{sub_label}", sub_body))
                segments.append((q_num, sub_body))
        else:
            segments.append((q_num, body))

        for key_id, seg_text in segments:
            marks_match = re.search(r"\(\s*(\d+(?:\.\d+)?)\s*(?:marks?|m)?\s*\)", seg_text, flags=re.IGNORECASE)
            seg_marks = float(marks_match.group(1)) if marks_match else part_default_marks
            seg_clean = re.sub(r"\(\s*\d+(?:\.\d+)?\s*(?:marks?|m)?\s*\)", "", seg_text, flags=re.IGNORECASE).strip()

            raw_points = re.split(r"\n+|(?<=[.!?])\s+(?=[A-Z])", seg_clean)
            concepts = [
                re.sub(r"^[•\-\*]+\s*", "", p).strip()
                for p in raw_points
                if len(re.sub(r"^[•\-\*]+\s*", "", p).strip()) >= 10
            ]
            if not concepts and seg_clean:
                concepts = [seg_clean[:300]]

            concepts = concepts[:8]
            per_item_marks = round(seg_marks / max(1, len(concepts)), 2)

            items = [
                RubricItemInput(
                    item_id=f"C{idx + 1}",
                    concept=concept,
                    marks=per_item_marks,
                    hint_keywords=[],
                )
                for idx, concept in enumerate(concepts)
            ]
            if items:
                if key_id not in rubrics_map:
                    rubrics_map[key_id] = items
                elif key_id == q_num and sub_splits:
                    rubrics_map[key_id].extend(items)
                    rubrics_map[key_id] = rubrics_map[key_id][:10]

    return rubrics_map


class LocalSemanticGrader:
    def __init__(self, model_name: str = "sentence-transformers/all-MiniLM-L6-v2") -> None:
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        self.model = SentenceTransformer(model_name, device=self.device)

    @staticmethod
    def split_chunks(text: str) -> List[str]:
        cleaned = re.sub(r"\s+", " ", text).strip()
        if not cleaned:
            return []
        raw_parts = re.split(r"(?<=[.!?;])\s+|\s+-\s+|\n+", cleaned)
        chunks = [p.strip() for p in raw_parts if len(p.strip()) >= 4]
        return chunks if chunks else [cleaned]

    @staticmethod
    def normalize_kw(text: str) -> str:
        t = text.lower().replace("λ", "lambda").replace("κ", "k")
        return re.sub(r"\s+", " ", t).strip()

    def grade(
        self, student_text: str, rubric: List[RubricItemInput]
    ) -> tuple[float, float, List[RubricItemScore]]:
        chunks = self.split_chunks(student_text)
        norm_answer = self.normalize_kw(student_text)
        max_total = round(sum(r.marks for r in rubric), 2)

        if not chunks or not rubric:
            empty_items = [
                RubricItemScore(
                    item_id=r.item_id,
                    concept=r.concept,
                    best_similarity=0.0,
                    matched_hints=[],
                    awarded_marks=0.0,
                    max_marks=r.marks,
                    status="missing",
                    matched_snippet="",
                )
                for r in rubric
            ]
            return 0.0, max_total, empty_items

        concept_texts = [r.concept for r in rubric]
        concept_embs = self.model.encode(
            concept_texts, normalize_embeddings=True, convert_to_numpy=True
        )
        chunk_embs = self.model.encode(
            chunks, normalize_embeddings=True, convert_to_numpy=True
        )
        sim_matrix = np.matmul(concept_embs, chunk_embs.T)

        awarded_total = 0.0
        results: List[RubricItemScore] = []

        for idx, item in enumerate(rubric):
            row_sims = sim_matrix[idx]
            best_col = int(np.argmax(row_sims))
            best_sim = round(float(row_sims[best_col]), 3)
            best_snippet = chunks[best_col]

            matched_hints = [
                kw
                for kw in item.hint_keywords
                if self.normalize_kw(kw) and self.normalize_kw(kw) in norm_answer
            ]

            if best_sim >= 0.48 or (best_sim >= 0.36 and len(matched_hints) >= 1):
                awarded = item.marks
                status = "matched"
            elif best_sim >= 0.30 or len(matched_hints) >= 1:
                awarded = round(item.marks * 0.5, 2)
                status = "partial"
            else:
                awarded = 0.0
                status = "missing"
                best_snippet = ""

            awarded_total += awarded
            results.append(
                RubricItemScore(
                    item_id=item.item_id,
                    concept=item.concept,
                    best_similarity=best_sim,
                    matched_hints=matched_hints,
                    awarded_marks=awarded,
                    max_marks=item.marks,
                    status=status,
                    matched_snippet=best_snippet,
                )
            )

        return round(awarded_total, 2), max_total, results


class FastApiVisionExtractor:
    def __init__(self) -> None:
        self.rapid = RapidOCR()
        self._client = None
        self._cached_key = ""

    def _get_client(self):
        api_key = os.getenv("GEMINI_API_KEY", "").strip()
        if not api_key:
            return None
        if genai is None or types is None:
            raise HTTPException(
                status_code=500,
                detail="google-genai package is not installed. Run: pip install google-genai",
            )
        if self._client is None or api_key != self._cached_key:
            self._client = genai.Client(api_key=api_key)
            self._cached_key = api_key
        return self._client

    @staticmethod
    def _encode_crop_jpeg(crop_bgr: np.ndarray) -> bytes:
        h, w = crop_bgr.shape[:2]
        max_dim = 1280
        if max(h, w) > max_dim:
            scale = max_dim / float(max(h, w))
            crop_bgr = cv2.resize(
                crop_bgr,
                (max(1, int(w * scale)), max(1, int(h * scale))),
                interpolation=cv2.INTER_AREA,
            )
        ok, buf = cv2.imencode(".jpg", crop_bgr, [int(cv2.IMWRITE_JPEG_QUALITY), 90])
        if not ok:
            raise HTTPException(status_code=500, detail="Failed to encode cropped image.")
        return buf.tobytes()

    def _rapid_fallback(self, crop_bgr: np.ndarray) -> tuple[str, int, float]:
        print("[EUNOMIA OCR] No GEMINI_API_KEY found; using local RapidOCR fallback.")
        result, _ = self.rapid(crop_bgr)
        if not result:
            return "", 0, 0.0
        boxes = []
        for box, text, score in result:
            cleaned = str(text).strip() if text else ""
            if not cleaned:
                continue
            ys = [float(pt[1]) for pt in box]
            xs = [float(pt[0]) for pt in box]
            y_center = (min(ys) + max(ys)) / 2.0
            boxes.append((y_center, min(xs), cleaned, float(score)))
        if not boxes:
            return "", 0, 0.0
        boxes.sort(key=lambda b: (round(b[0] / 22.0), b[1]))
        lines = [b[2] for b in boxes]
        scores = [b[3] for b in boxes]
        return "\n".join(lines), len(lines), round(float(np.mean(scores)), 3)

    def extract_many(self, crops: List[tuple[int, np.ndarray]]) -> tuple[str, int, float]:
        client = self._get_client()
        if client is None:
            all_parts: List[str] = []
            total_lines = 0
            confs: List[float] = []
            for page_num, crop_bgr in crops:
                txt, lc, conf = self._rapid_fallback(crop_bgr)
                if txt:
                    prefix = f"[Page {page_num}]\n" if len(crops) > 1 else ""
                    all_parts.append(f"{prefix}{txt}")
                    total_lines += lc
                    confs.append(conf)
            avg_c = round(float(np.mean(confs)), 3) if confs else 0.0
            return "\n\n".join(all_parts), total_lines, avg_c

        model_name = (
            os.getenv("EUNOMIA_OCR_MODEL", VISION_OCR_MODEL).strip()
            or "gemini-2.5-flash-lite"
        )
        contents: List[object] = []
        for idx, (page_num, crop_bgr) in enumerate(crops, start=1):
            if len(crops) > 1:
                contents.append(f"Image {idx} (Page {page_num}):")
            contents.append(
                types.Part.from_bytes(
                    data=self._encode_crop_jpeg(crop_bgr), mime_type="image/jpeg"
                )
            )

        prompt = (
            "Transcribe all handwritten or printed student answer text across these cropped page region(s) in exact order, "
            "including the question number at the start if visible. Preserve line breaks and punctuation. "
            "Do not guess or invent words that are illegible; mark unreadable words as [?]. "
            "Output only the transcribed text with no commentary."
        )
        contents.append(prompt)

        delays = [0.6, 1.4]
        last_err: Optional[Exception] = None
        max_tokens = min(4096, max(512, 450 * len(crops)))
        for attempt in range(len(delays) + 1):
            try:
                response = client.models.generate_content(
                    model=model_name,
                    contents=contents,
                    config=types.GenerateContentConfig(
                        temperature=0.0,
                        max_output_tokens=max_tokens,
                    ),
                )
                text = (response.text or "").strip()
                print(
                    f"[EUNOMIA OCR] Gemini ({model_name}) extracted {len(text)} chars across {len(crops)} region(s)."
                )
                line_count = len([ln for ln in text.splitlines() if ln.strip()])
                return text, max(1, line_count) if text else 0, 0.92 if text else 0.0
            except Exception as exc:
                last_err = exc
                print(f"[EUNOMIA OCR] Gemini attempt {attempt + 1} failed: {exc}")
                if attempt < len(delays):
                    time.sleep(delays[attempt])

        raise HTTPException(
            status_code=502,
            detail=f"Gemini OCR failed ({model_name}): {last_err}",
        )


def resolve_document(doc_name: str, upload_dir: Path, project_root: Path) -> Path:
    safe_name = Path(doc_name).name
    for path in [upload_dir / safe_name, project_root / safe_name]:
        if (
            path.exists()
            and path.is_file()
            and path.suffix.lower() in SUPPORTED_SCRIPT_EXTS
        ):
            return path
    raise HTTPException(status_code=404, detail=f"File '{safe_name}' not found.")


def load_page_bgr(doc_path: Path, page_number: int, dpi: int = 150) -> np.ndarray:
    ext = doc_path.suffix.lower()
    if ext == ".pdf":
        doc = pymupdf.open(str(doc_path))
        try:
            if page_number < 1 or page_number > len(doc):
                raise HTTPException(status_code=400, detail="Invalid page_number.")
            pix = doc[page_number - 1].get_pixmap(dpi=dpi)
            arr = np.frombuffer(pix.samples, dtype=np.uint8).reshape(
                pix.height, pix.width, pix.n
            )
            if pix.n == 4:
                return cv2.cvtColor(arr, cv2.COLOR_RGBA2BGR)
            if pix.n == 3:
                return cv2.cvtColor(arr, cv2.COLOR_RGB2BGR)
            return cv2.cvtColor(arr, cv2.COLOR_GRAY2BGR)
        finally:
            doc.close()

    if page_number != 1:
        raise HTTPException(status_code=400, detail="Image files only have page 1.")
    img_bgr = cv2.imread(str(doc_path), cv2.IMREAD_COLOR)
    if img_bgr is None:
        raise HTTPException(status_code=400, detail="Could not decode uploaded image.")
    return img_bgr


def save_multi_crops(
    pdf_name: str,
    question_id: str,
    boxes: List[PageBoxInput],
    upload_dir: Path,
    project_root: Path,
    crop_dir: Path,
) -> tuple[List[tuple[int, np.ndarray]], str]:
    doc_path = resolve_document(pdf_name, upload_dir, project_root)
    safe_qid = re.sub(r"[^a-zA-Z0-9_-]", "_", question_id.strip() or "q")
    crops_out: List[tuple[int, np.ndarray]] = []
    first_crop_url = ""

    ext = doc_path.suffix.lower()
    pdf_doc = pymupdf.open(str(doc_path)) if ext == ".pdf" else None
    try:
        for idx, item in enumerate(boxes):
            if pdf_doc is not None:
                if item.page_number < 1 or item.page_number > len(pdf_doc):
                    raise HTTPException(
                        status_code=400, detail=f"Invalid page_number {item.page_number}."
                    )
                pix = pdf_doc[item.page_number - 1].get_pixmap(dpi=150)
                arr = np.frombuffer(pix.samples, dtype=np.uint8).reshape(
                    pix.height, pix.width, pix.n
                )
                if pix.n == 4:
                    page_bgr = cv2.cvtColor(arr, cv2.COLOR_RGBA2BGR)
                elif pix.n == 3:
                    page_bgr = cv2.cvtColor(arr, cv2.COLOR_RGB2BGR)
                else:
                    page_bgr = cv2.cvtColor(arr, cv2.COLOR_GRAY2BGR)
            else:
                page_bgr = load_page_bgr(doc_path, item.page_number, dpi=150)

            h, w = page_bgr.shape[:2]
            nx0, ny0, nx1, ny1 = item.box_norm
            x0 = int(w * max(0.0, min(1.0, min(nx0, nx1))))
            y0 = int(h * max(0.0, min(1.0, min(ny0, ny1))))
            x1 = int(w * max(0.0, min(1.0, max(nx0, nx1))))
            y1 = int(h * max(0.0, min(1.0, max(ny0, ny1))))

            crop_bgr = (
                page_bgr if (x1 - x0 < 5 or y1 - y0 < 5) else page_bgr[y0:y1, x0:x1]
            )
            crops_out.append((item.page_number, crop_bgr))

            if idx == 0:
                crop_filename = f"{safe_qid}_p{item.page_number:03d}.png"
                cv2.imwrite(str(crop_dir / crop_filename), crop_bgr)
                first_crop_url = f"/api/crops/{crop_filename}"
    finally:
        if pdf_doc is not None:
            pdf_doc.close()

    return crops_out, first_crop_url