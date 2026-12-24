# EUNOMIA Semantic Rubric Grader

EUNOMIA is a local web app for grading handwritten answers. It lets you upload a
student script and answer key, select answer regions from each PDF page, extract
the handwritten text, and compare it with rubric items using semantic similarity.

The app uses local OCR by default. A Gemini API key can optionally be added for
Gemini Vision OCR.

## Requirements

- Python 3.10 or newer
- `pip`

## Run locally

1. Create and activate a virtual environment:

   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

2. Install the dependencies:

   ```powershell
   python -m pip install --upgrade pip
   python -m pip install -r requirements.txt
   ```

3. Create your local environment file:

   ```powershell
   Copy-Item .env.example .env
   ```

   Add your Gemini API key to `.env` only if you want Gemini Vision OCR. The
   `.env` file is ignored by Git and must never be committed.

4. Start the server:

   ```powershell
   python -m uvicorn backend.app:app --reload --host 127.0.0.1 --port 8000
   ```

5. Open <http://127.0.0.1:8000> in your browser.

## Teacher Pipeline

- Open <http://127.0.0.1:8000> for the teacher dashboard.
- Select an allocated answer sheet to open the existing evaluator with that
  PDF and answer key preloaded.
- The original evaluator remains available at
  <http://127.0.0.1:8000/evaluator/>.
- Teacher-approved marks and reduced-mark reasons are stored locally in the
  browser. Submitted results are retained by the temporary FastAPI repository
  in `backend/teacher_pipeline/`.

## Usage

1. Upload a student PDF or image.
2. Upload an answer key in PDF, DOCX, TXT, or Markdown format.
3. Select the answer region on the page.
4. Extract the text and review the rubric-based score.

Uploaded files and generated crops are stored locally and excluded from Git.
