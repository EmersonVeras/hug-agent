from datetime import datetime
from uuid import uuid4

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


def uuid_str() -> str:
    return str(uuid4())


class Tenant(Base):
    __tablename__ = "admin_tenants"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_str)
    name: Mapped[str] = mapped_column(String(120), nullable=False, unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)

    users: Mapped[list["AdminUser"]] = relationship(back_populates="tenant")
    patients: Mapped[list["AdminPatient"]] = relationship(back_populates="tenant")


class AdminUser(Base):
    __tablename__ = "admin_users"
    __table_args__ = (UniqueConstraint("tenant_id", "email", name="uq_admin_user_tenant_email"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_str)
    tenant_id: Mapped[str] = mapped_column(ForeignKey("admin_tenants.id"), nullable=False, index=True)
    email: Mapped[str] = mapped_column(String(255), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str] = mapped_column(String(160), nullable=False)
    role: Mapped[str] = mapped_column(String(40), nullable=False, default="psychologist")
    is_active: Mapped[bool] = mapped_column(default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)

    tenant: Mapped[Tenant] = relationship(back_populates="users")


class AdminPatient(Base):
    __tablename__ = "admin_patients"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_str)
    tenant_id: Mapped[str] = mapped_column(ForeignKey("admin_tenants.id"), nullable=False, index=True)
    created_by_user_id: Mapped[str] = mapped_column(ForeignKey("admin_users.id"), nullable=False)
    full_name: Mapped[str] = mapped_column(String(160), nullable=False)
    date_of_birth: Mapped[str | None] = mapped_column(String(20), nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="active")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)

    tenant: Mapped[Tenant] = relationship(back_populates="patients")
    sessions: Mapped[list["PatientSession"]] = relationship(back_populates="patient")
    notes: Mapped[list["PatientNote"]] = relationship(back_populates="patient")
    evaluations: Mapped[list["EvaluationRecord"]] = relationship(back_populates="patient")


class PatientSession(Base):
    __tablename__ = "patient_sessions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_str)
    tenant_id: Mapped[str] = mapped_column(ForeignKey("admin_tenants.id"), nullable=False, index=True)
    patient_id: Mapped[str] = mapped_column(ForeignKey("admin_patients.id"), nullable=False, index=True)
    created_by_user_id: Mapped[str] = mapped_column(ForeignKey("admin_users.id"), nullable=False)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    occurred_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)

    patient: Mapped["AdminPatient"] = relationship(back_populates="sessions")
    notes: Mapped[list["PatientNote"]] = relationship(back_populates="session")
    evaluations: Mapped[list["EvaluationRecord"]] = relationship(back_populates="session")


class PatientNote(Base):
    __tablename__ = "patient_notes"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_str)
    tenant_id: Mapped[str] = mapped_column(ForeignKey("admin_tenants.id"), nullable=False, index=True)
    patient_id: Mapped[str] = mapped_column(ForeignKey("admin_patients.id"), nullable=False, index=True)
    session_id: Mapped[str | None] = mapped_column(ForeignKey("patient_sessions.id"), nullable=True, index=True)
    created_by_user_id: Mapped[str] = mapped_column(ForeignKey("admin_users.id"), nullable=False)
    note_type: Mapped[str] = mapped_column(String(40), nullable=False, default="general")
    content: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)

    patient: Mapped["AdminPatient"] = relationship(back_populates="notes")
    session: Mapped["PatientSession | None"] = relationship(back_populates="notes")


class EvaluationCriterion(Base):
    __tablename__ = "evaluation_criteria"
    __table_args__ = (UniqueConstraint("tenant_id", "name", name="uq_criterion_tenant_name"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_str)
    tenant_id: Mapped[str] = mapped_column(ForeignKey("admin_tenants.id"), nullable=False, index=True)
    created_by_user_id: Mapped[str] = mapped_column(ForeignKey("admin_users.id"), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    scale_min: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    scale_max: Mapped[int] = mapped_column(Integer, nullable=False, default=10)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)

    records: Mapped[list["EvaluationRecord"]] = relationship(back_populates="criterion")


class EvaluationRecord(Base):
    __tablename__ = "evaluation_records"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid_str)
    tenant_id: Mapped[str] = mapped_column(ForeignKey("admin_tenants.id"), nullable=False, index=True)
    patient_id: Mapped[str] = mapped_column(ForeignKey("admin_patients.id"), nullable=False, index=True)
    session_id: Mapped[str | None] = mapped_column(ForeignKey("patient_sessions.id"), nullable=True, index=True)
    criterion_id: Mapped[str] = mapped_column(ForeignKey("evaluation_criteria.id"), nullable=False, index=True)
    created_by_user_id: Mapped[str] = mapped_column(ForeignKey("admin_users.id"), nullable=False)
    score: Mapped[int] = mapped_column(Integer, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    recorded_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)

    patient: Mapped["AdminPatient"] = relationship(back_populates="evaluations")
    session: Mapped["PatientSession | None"] = relationship(back_populates="evaluations")
    criterion: Mapped["EvaluationCriterion"] = relationship(back_populates="records")
