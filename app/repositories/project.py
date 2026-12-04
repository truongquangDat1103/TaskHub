from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Project
from app.models.enums import ProjectStatus
from app.repositories.base import BaseRepository
from app.schemas.pagination import PaginationParams


class ProjectRepository(BaseRepository[Project]):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(Project, session)

    async def paginate_by_workspace(
        self,
        workspace_id: int,
        *,
        status: ProjectStatus | None = None,
        pagination: PaginationParams | None = None,
    ) -> tuple[list[Project], int]:
        filters = [Project.workspace_id == workspace_id]
        if status is not None:
            filters.append(Project.status == status)
        return await self.paginate(*filters, pagination=pagination)
