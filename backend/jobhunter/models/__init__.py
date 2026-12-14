"""Modèles SQLAlchemy mappés sur db/schema.sql (D-10)."""

import uuid
from datetime import datetime

from sqlalchemy import ARRAY, BigInteger, ForeignKey, Integer, SmallInteger, String, Text, func
from sqlalchemy.dialects.postgresql import ENUM, JSONB, UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


def _enum(name: str, *values: str) -> ENUM:
    return ENUM(*values, name=name, create_type=False)


CONTRACTS = ("cdi", "cdd", "freelance", "alternance", "stage", "interim", "autre", "inconnu")
REMOTES = ("sur_site", "hybride", "full_remote", "inconnu")
STATUSES = ("active", "expiree", "archivee")
PREFILTERS = ("en_attente", "retenue", "rejetee")


class Source(Base):
    __tablename__ = "source"
    id: Mapped[str] = mapped_column(Text, primary_key=True)
    label: Mapped[str] = mapped_column(Text)
    kind: Mapped[str] = mapped_column(Text)
    enabled: Mapped[bool] = mapped_column(default=True)
    config: Mapped[dict] = mapped_column(JSONB, default=dict)
    last_success_at: Mapped[datetime | None]


class DedupGroup(Base):
    __tablename__ = "dedup_group"
    id: Mapped[uuid.UUID] = mapped_column(
        UUID, primary_key=True, server_default=func.gen_random_uuid()
    )
    master_offer_id: Mapped[uuid.UUID | None] = mapped_column(UUID)
    manual_override: Mapped[bool] = mapped_column(default=False)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class JobOffer(Base):
    __tablename__ = "job_offer"
    id: Mapped[uuid.UUID] = mapped_column(
        UUID, primary_key=True, server_default=func.gen_random_uuid()
    )
    dedup_group_id: Mapped[uuid.UUID | None] = mapped_column(UUID, ForeignKey("dedup_group.id"))
    title_raw: Mapped[str] = mapped_column(Text)
    title_normalized: Mapped[str] = mapped_column(Text)
    title_family: Mapped[str | None] = mapped_column(Text)
    company_raw: Mapped[str | None] = mapped_column(Text)
    company_normalized: Mapped[str | None] = mapped_column(Text)
    description: Mapped[str] = mapped_column(Text)
    description_core: Mapped[str | None] = mapped_column(Text)
    language: Mapped[str | None] = mapped_column(String(2))
    skills_extracted: Mapped[list[str]] = mapped_column(ARRAY(Text), default=list)
    location_raw: Mapped[str | None] = mapped_column(Text)
    city: Mapped[str | None] = mapped_column(Text)
    postcode: Mapped[str | None] = mapped_column(String(5))
    department: Mapped[str | None] = mapped_column(String(3))
    insee_code: Mapped[str | None] = mapped_column(String(5))
    remote: Mapped[str] = mapped_column(_enum("remote_mode", *REMOTES), default="inconnu")
    contract: Mapped[str] = mapped_column(_enum("contract_type", *CONTRACTS), default="inconnu")
    salary_min: Mapped[int | None] = mapped_column(Integer)
    salary_max: Mapped[int | None] = mapped_column(Integer)
    salary_period: Mapped[str | None] = mapped_column(Text)
    experience_min_years: Mapped[int | None] = mapped_column(SmallInteger)
    published_at: Mapped[datetime | None]
    collected_at: Mapped[datetime] = mapped_column(server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now(), onupdate=func.now())
    expires_at: Mapped[datetime | None]
    status: Mapped[str] = mapped_column(_enum("offer_status", *STATUSES), default="active")
    original_url: Mapped[str | None] = mapped_column(Text)
    apply_url: Mapped[str | None] = mapped_column(Text)
    apply_url_canonical: Mapped[str | None] = mapped_column(Text)
    content_hash: Mapped[str] = mapped_column(String(64))
    prefilter: Mapped[str] = mapped_column(
        _enum("prefilter_state", *PREFILTERS), default="en_attente"
    )
    prefilter_reasons: Mapped[list[str]] = mapped_column(ARRAY(Text), default=list)
    commute_minutes: Mapped[int | None] = mapped_column(SmallInteger)

    sources: Mapped[list["JobOfferSource"]] = relationship(back_populates="offer")


class JobOfferSource(Base):
    __tablename__ = "job_offer_source"
    offer_id: Mapped[uuid.UUID] = mapped_column(
        UUID, ForeignKey("job_offer.id", ondelete="CASCADE")
    )
    source_id: Mapped[str] = mapped_column(Text, ForeignKey("source.id"), primary_key=True)
    source_offer_id: Mapped[str] = mapped_column(Text, primary_key=True)
    source_url: Mapped[str | None] = mapped_column(Text)
    first_seen_at: Mapped[datetime] = mapped_column(server_default=func.now())
    last_seen_at: Mapped[datetime] = mapped_column(server_default=func.now())
    raw_payload: Mapped[dict | None] = mapped_column(JSONB)

    offer: Mapped[JobOffer] = relationship(back_populates="sources")


class JobOfferHistory(Base):
    __tablename__ = "job_offer_history"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    offer_id: Mapped[uuid.UUID] = mapped_column(
        UUID, ForeignKey("job_offer.id", ondelete="CASCADE")
    )
    changed_at: Mapped[datetime] = mapped_column(server_default=func.now())
    changes: Mapped[dict] = mapped_column(JSONB)


RUN_STATES = ("requested", "running", "success", "partial", "failed", "quota_reached")


class PipelineRun(Base):
    __tablename__ = "pipeline_run"
    id: Mapped[uuid.UUID] = mapped_column(
        UUID, primary_key=True, server_default=func.gen_random_uuid()
    )
    trigger: Mapped[str] = mapped_column(Text)
    steps: Mapped[list[str]] = mapped_column(ARRAY(Text))
    state: Mapped[str] = mapped_column(_enum("run_state", *RUN_STATES), default="requested")
    started_at: Mapped[datetime] = mapped_column(server_default=func.now())
    finished_at: Mapped[datetime | None]
    stats: Mapped[dict] = mapped_column(JSONB, default=dict)
    error: Mapped[str | None] = mapped_column(Text)


class CollectionError(Base):
    __tablename__ = "collection_error"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    run_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID, ForeignKey("pipeline_run.id", ondelete="CASCADE")
    )
    source_id: Mapped[str | None] = mapped_column(Text, ForeignKey("source.id"))
    occurred_at: Mapped[datetime] = mapped_column(server_default=func.now())
    message: Mapped[str] = mapped_column(Text)
    context: Mapped[dict | None] = mapped_column(JSONB)


class AtsCompany(Base):
    __tablename__ = "ats_company"
    id: Mapped[uuid.UUID] = mapped_column(
        UUID, primary_key=True, server_default=func.gen_random_uuid()
    )
    company_normalized: Mapped[str] = mapped_column(Text)
    company_name: Mapped[str | None] = mapped_column(Text)
    ats: Mapped[str] = mapped_column(Text)
    board_slug: Mapped[str] = mapped_column(Text)
    enabled: Mapped[bool] = mapped_column(default=True)
    origin: Mapped[str] = mapped_column(Text, default="decouverte")
    discovered_at: Mapped[datetime] = mapped_column(server_default=func.now())
    last_checked_at: Mapped[datetime | None]


class AtsProbe(Base):
    __tablename__ = "ats_probe"
    company_normalized: Mapped[str] = mapped_column(Text, primary_key=True)
    company_name: Mapped[str] = mapped_column(Text)
    probed_at: Mapped[datetime] = mapped_column(server_default=func.now())
    found: Mapped[bool]


class SearchCriteria(Base):
    __tablename__ = "search_criteria"
    id: Mapped[int] = mapped_column(SmallInteger, primary_key=True, default=1)
    data: Mapped[dict] = mapped_column(JSONB)
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now(), onupdate=func.now())
