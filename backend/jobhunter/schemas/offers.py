import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, HttpUrl

Contract = Literal["cdi", "cdd", "freelance", "alternance", "stage", "interim", "autre", "inconnu"]
Remote = Literal["sur_site", "hybride", "full_remote", "inconnu"]
Status = Literal["active", "expiree", "archivee"]


class OfferManualIn(BaseModel):
    title: str = Field(min_length=2, max_length=300)
    company: str | None = Field(default=None, max_length=200)
    description: str = Field(min_length=20, max_length=100_000)
    location: str | None = Field(default=None, max_length=200)
    url: HttpUrl | None = None
    contract: Contract | None = None
    remote: Remote | None = None
    salary: str | None = Field(default=None, max_length=100)
    published_at: datetime | None = None


class OfferPatch(BaseModel):
    status: Status


class OfferSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    title_raw: str
    title_family: str | None
    company_raw: str | None
    city: str | None
    department: str | None
    remote: Remote
    contract: Contract
    salary_min: int | None
    salary_max: int | None
    salary_period: str | None
    published_at: datetime | None
    collected_at: datetime
    status: Status
    prefilter: Literal["en_attente", "retenue", "rejetee"]
    prefilter_reasons: list[str]
    commute_minutes: int | None = None
    sources: list[str] = []
    duplicate_count: int = 0


class DuplicateRef(BaseModel):
    id: uuid.UUID
    title_raw: str
    company_raw: str | None
    city: str | None
    sources: list[str]
    is_master: bool


class OfferDetail(OfferSummary):
    description: str
    location_raw: str | None
    postcode: str | None
    original_url: str | None
    apply_url: str | None
    updated_at: datetime
    dedup_group_id: uuid.UUID | None = None
    duplicates: list[DuplicateRef] = []


class OfferPage(BaseModel):
    items: list[OfferSummary]
    total: int
    page: int
    page_size: int


class SplitIn(BaseModel):
    offer_id: uuid.UUID


class MergeIn(BaseModel):
    offer_ids: list[uuid.UUID] = Field(min_length=2, max_length=20)


class RunOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    trigger: str
    steps: list[str]
    state: str
    started_at: datetime
    finished_at: datetime | None
    stats: dict
    error: str | None
    errors: list[str] = []


class AtsCompanyOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    company_name: str | None
    company_normalized: str
    ats: str
    board_slug: str
    enabled: bool
    origin: str
    discovered_at: datetime
    last_checked_at: datetime | None
    offers: int = 0


class AtsCompanyPatch(BaseModel):
    enabled: bool


class AtsCompanyIn(BaseModel):
    name: str = Field(min_length=2, max_length=100)
