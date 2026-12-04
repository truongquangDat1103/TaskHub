from __future__ import annotations

from datetime import UTC, datetime
from typing import Annotated

from pydantic import ConfigDict, Field, PositiveInt, field_validator

from app.core.constants import (
    PROJECT_DESCRIPTION_MAX_LENGTH,
    PROJECT_NAME_MAX_LENGTH,
    PROJECT_NAME_MIN_LENGTH,
)
from app.core.messages import FIELD_CANNOT_BE_NULL
from app.models.enums import ProjectStatus
from app.schemas.base import BaseSchema
from app.schemas.pagination import Page, PaginationParams

ProjectName = Annotated[
    str,
    Field(min_length=PROJECT_NAME_MIN_LENGTH, max_length=PROJECT_NAME_MAX_LENGTH),
]
ProjectDescription = Annotated[
    str,
    Field(max_length=PROJECT_DESCRIPTION_MAX_LENGTH),
]


class ProjectCreate(BaseSchema):
    name: ProjectName
    description: ProjectDescription | None = None


class ProjectUpdate(BaseSchema):
    name: ProjectName | None = None
    description: ProjectDescription | None = None
    status: ProjectStatus | None = None

    @field_validator("name", "status")
    @classmethod
    def reject_explicit_null(
        cls, value: str | ProjectStatus | None
    ) -> str | ProjectStatus:
        if value is None:
            raise ValueError(FIELD_CANNOT_BE_NULL)
        return value


class ProjectRead(BaseSchema):
    model_config = ConfigDict(from_attributes=True)

    id: PositiveInt
    workspace_id: PositiveInt
    name: str
    description: str | None = None
    status: ProjectStatus
    created_at: datetime

    @field_validator("created_at", mode="after")
    @classmethod
    def ensure_utc(cls, value: datetime) -> datetime:
        if value.tzinfo is None:
            return value.replace(tzinfo=UTC)
        return value.astimezone(UTC)


class ProjectQuery(PaginationParams):
    status: ProjectStatus | None = None


ProjectPage = Page[ProjectRead]
