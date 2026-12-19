"""Auth endpoints: login, logout (stateless), me."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..auth import create_token, get_current_user, verify_password
from ..database import get_db
from .. import models as m
from ..schemas import LoginRequest

router = APIRouter(tags=["auth"])


@router.post("/auth/login")
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    user = db.query(m.User).filter(m.User.email == payload.email).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(401, "Invalid email or password")
    if not user.is_active:
        raise HTTPException(401, "Account is inactive")
    return {"access_token": create_token(user), "token_type": "bearer",
            "user": {"id": user.id, "email": user.email, "full_name": user.full_name,
                     "role": user.role}}


@router.post("/auth/logout")
def logout(user: m.User = Depends(get_current_user)):
    return {"ok": True, "message": "Logged out (token discarded client-side)"}


@router.get("/auth/me")
def me(user: m.User = Depends(get_current_user)):
    return {"id": user.id, "email": user.email, "full_name": user.full_name,
            "role": user.role, "employee_id": user.employee_id}
