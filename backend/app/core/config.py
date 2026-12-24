import os
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[3]
BACKEND_DIR = PROJECT_ROOT / "backend"
DATA_DIR = BACKEND_DIR / "data"
STORAGE_DIR = BACKEND_DIR / "storage"
UPLOAD_DIR = BACKEND_DIR / "uploads"

ADMIN_USERNAME = os.getenv("EUNOMIA_ADMIN_USERNAME", "admin")
ADMIN_PASSWORD = os.getenv("EUNOMIA_ADMIN_PASSWORD", "admin123")
TEACHER_USERNAME = os.getenv("EUNOMIA_TEACHER_USERNAME", "teacher")
TEACHER_PASSWORD = os.getenv("EUNOMIA_TEACHER_PASSWORD", "teacher123")
AUTH_SECRET = os.getenv("EUNOMIA_AUTH_SECRET", "change-this-development-secret")
