from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from backend.app.core.security import (
    create_admin_token,
    create_role_token,
    verify_admin,
    verify_teacher,
)


router = APIRouter(prefix="/api/auth", tags=["auth"])


class LoginRequest(BaseModel):
    username: str
    password: str
    role: str = "admin"


@router.post("/login")
def login(payload: LoginRequest) -> dict:
    role = payload.role.strip().lower()
    if role == "admin":
        if not verify_admin(payload.username.strip(), payload.password):
            raise HTTPException(status_code=401, detail="Invalid admin username or password.")
        return {"access_token": create_admin_token(), "token_type": "bearer", "role": "admin", "name": "Administrator"}
    if role == "teacher":
        if not verify_teacher(payload.username.strip(), payload.password):
            raise HTTPException(status_code=401, detail="Invalid teacher username or password.")
        return {"access_token": create_role_token("teacher"), "token_type": "bearer", "role": "teacher", "name": "Teacher"}
    raise HTTPException(status_code=400, detail="Unsupported login role.")
