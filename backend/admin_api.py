from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from .admin_auth import create_access_token, get_current_admin_user, hash_password, verify_password
from .admin_models import AdminPatient, AdminUser, Tenant
from .db import get_session


router = APIRouter(prefix="/admin", tags=["admin"])
bearer = HTTPBearer(auto_error=False)


class RegisterRequest(BaseModel):
    tenant_name: str = Field(min_length=2, max_length=120)
    full_name: str = Field(min_length=2, max_length=160)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class LoginRequest(BaseModel):
    tenant_name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(min_length=8, max_length=72)

class PatientCreateRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=160)
    date_of_birth: str | None = None


def resolve_current_user(
    session: Session = Depends(get_session),
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
) -> AdminUser:
    return get_current_admin_user(session, credentials)


@router.post("/auth/register")
def register(request: RegisterRequest, session: Session = Depends(get_session)):
    existing_tenant = session.scalars(select(Tenant).where(Tenant.name == request.tenant_name)).first()
    if existing_tenant is not None:
        raise HTTPException(status_code=400, detail="Tenant already exists")

    tenant = Tenant(name=request.tenant_name)
    session.add(tenant)
    session.flush()

    user = AdminUser(
        tenant_id=tenant.id,
        email=request.email.lower(),
        password_hash=hash_password(request.password),
        full_name=request.full_name,
    )
    session.add(user)
    session.commit()
    session.refresh(user)

    return {
        "access_token": create_access_token(user=user),
        "token_type": "bearer",
        "tenant": {"id": tenant.id, "name": tenant.name},
        "user": {"id": user.id, "email": user.email, "full_name": user.full_name},
    }


@router.post("/auth/login")
def login(request: LoginRequest, session: Session = Depends(get_session)):
    tenant = session.scalars(select(Tenant).where(Tenant.name == request.tenant_name)).first()
    if tenant is None:
        raise HTTPException(status_code=401, detail="Invalid credentials")

    user_stmt = select(AdminUser).where(
        AdminUser.tenant_id == tenant.id,
        AdminUser.email == request.email.lower(),
    )
    user = session.scalars(user_stmt).first()
    if user is None or not verify_password(request.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid credentials")

    return {
        "access_token": create_access_token(user=user),
        "token_type": "bearer",
        "tenant_id": user.tenant_id,
        "user": {"id": user.id, "email": user.email, "full_name": user.full_name},
    }


@router.get("/me")
def me(current_user: AdminUser = Depends(resolve_current_user)):
    return {
        "id": current_user.id,
        "tenant_id": current_user.tenant_id,
        "email": current_user.email,
        "full_name": current_user.full_name,
        "role": current_user.role,
    }


@router.get("/patients")
def list_patients(
    session: Session = Depends(get_session),
    current_user: AdminUser = Depends(resolve_current_user),
):
    stmt = select(AdminPatient).where(AdminPatient.tenant_id == current_user.tenant_id).order_by(AdminPatient.created_at.desc())
    patients = session.scalars(stmt).all()
    return [
        {
            "id": patient.id,
            "full_name": patient.full_name,
            "status": patient.status,
            "created_at": patient.created_at,
        }
        for patient in patients
    ]


@router.post("/patients")
def create_patient(
    request: PatientCreateRequest,
    session: Session = Depends(get_session),
    current_user: AdminUser = Depends(resolve_current_user),
):
    patient = AdminPatient(
        tenant_id=current_user.tenant_id,
        created_by_user_id=current_user.id,
        full_name=request.full_name,
        date_of_birth=request.date_of_birth,
    )
    session.add(patient)
    session.commit()
    session.refresh(patient)
    return {
        "id": patient.id,
        "full_name": patient.full_name,
        "status": patient.status,
        "created_at": patient.created_at,
    }
