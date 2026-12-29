"""Authentication and candidate profile endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, serialize_user
from app.core.security import create_access_token, hash_password, verify_password
from app.db.database import get_db
from app.db.models import JobPreference, NotificationPreference, SchedulerConfig, User
from app.db.schemas import CandidateProfileUpdate, TokenResponse, UserLogin, UserRegister
from app.portals.registry import ensure_user_portals
from app.services.automation import log_audit
from app.services.excel_tracker import sync_user_workbook

router = APIRouter(prefix="/api", tags=["Auth & Profile"])


@router.post("/auth/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(payload: UserRegister, db: Session = Depends(get_db)):
    existing = db.query(User).filter(User.email == payload.email.lower()).first()
    if existing:
        raise HTTPException(status_code=400, detail="An account with this email already exists")

    user = User(
        email=payload.email.lower(),
        full_name=payload.full_name.strip(),
        hashed_password=hash_password(payload.password),
        approved_qa={
            "Are you legally authorized to work in India?": "Yes",
            "Are you willing to relocate?": "Open to discuss",
        },
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    db.add(JobPreference(user_id=user.id))
    db.add(SchedulerConfig(user_id=user.id))
    db.add(NotificationPreference(user_id=user.id, email_address=user.email))
    db.commit()

    ensure_user_portals(db, user.id)
    sync_user_workbook(db, user.id, action="init")
    log_audit(db, user.id, "auth", "user_registered", "user", str(user.id))

    token = create_access_token(user.id, {"email": user.email})
    return TokenResponse(access_token=token, user=serialize_user(user))


@router.post("/auth/login", response_model=TokenResponse)
def login(payload: UserLogin, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email.lower()).first()
    if not user or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Invalid email or password")

    ensure_user_portals(db, user.id)
    log_audit(db, user.id, "auth", "user_login", "user", str(user.id))
    token = create_access_token(user.id, {"email": user.email})
    return TokenResponse(access_token=token, user=serialize_user(user))


@router.get("/auth/me")
def get_me(user: User = Depends(get_current_user)):
    return serialize_user(user)


@router.put("/profile")
def update_profile(
    payload: CandidateProfileUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    data = payload.model_dump(exclude_unset=True)
    for k, v in data.items():
        setattr(user, k, v)
    db.commit()
    db.refresh(user)
    log_audit(db, user.id, "profile", "profile_updated", "user", str(user.id), details={"fields": list(data.keys())})
    return serialize_user(user)
