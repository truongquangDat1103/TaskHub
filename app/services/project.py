from __future__ import annotations

from app.core.exceptions import NotFoundException
from app.core.messages import (
    PROJECT_FORBIDDEN,
    PROJECT_NOT_FOUND,
    WORKSPACE_NOT_FOUND,
)
from app.models import Project, User
from app.models.enums import ProjectStatus, WorkspaceRole
from app.repositories.project import ProjectRepository
from app.repositories.workspace import WorkspaceRepository
from app.schemas.project import (
    ProjectCreate,
    ProjectPage,
    ProjectQuery,
    ProjectRead,
    ProjectUpdate,
)
from app.services.cache import TaskCacheService
from app.services.permissions import require_project_access, require_workspace_access


class ProjectService:
    def __init__(
        self,
        repository: ProjectRepository,
        workspace_repository: WorkspaceRepository,
        cache_service: TaskCacheService | None = None,
    ) -> None:
        self.repository = repository
        self.workspace_repository = workspace_repository
        self.cache_service = cache_service

    async def create(
        self, workspace_id: int, payload: ProjectCreate, user: User
    ) -> Project:
        workspace = await self.workspace_repository.get(workspace_id)
        if workspace is None:
            raise NotFoundException(WORKSPACE_NOT_FOUND)

        await require_workspace_access(
            self.workspace_repository,
            workspace_id,
            user,
            allowed_roles=(WorkspaceRole.OWNER, WorkspaceRole.EDITOR),
            forbidden_message=PROJECT_FORBIDDEN,
        )

        project = Project(
            workspace_id=workspace_id,
            name=payload.name,
            description=payload.description,
            status=ProjectStatus.ACTIVE,
        )
        return await self.repository.create(project)

    async def list_by_workspace(
        self,
        workspace_id: int,
        query: ProjectQuery,
        user: User,
    ) -> ProjectPage:
        workspace = await self.workspace_repository.get(workspace_id)
        if workspace is None:
            raise NotFoundException(WORKSPACE_NOT_FOUND)

        await require_workspace_access(self.workspace_repository, workspace_id, user)

        projects, total = await self.repository.paginate_by_workspace(
            workspace_id,
            status=query.status,
            pagination=query,
        )
        return ProjectPage(
            items=[ProjectRead.model_validate(p) for p in projects],
            total=total,
            page=query.page,
            limit=query.limit,
        )

    async def get(self, project_id: int, user: User) -> Project:
        project = await self.repository.get(project_id)
        if project is None:
            raise NotFoundException(PROJECT_NOT_FOUND)

        await require_project_access(self.workspace_repository, project, user)
        return project

    async def update(
        self, project_id: int, payload: ProjectUpdate, user: User
    ) -> Project:
        project = await self.repository.get(project_id)
        if project is None:
            raise NotFoundException(PROJECT_NOT_FOUND)

        await require_project_access(
            self.workspace_repository,
            project,
            user,
            write=True,
            check_archived=False,
        )

        values = payload.model_dump(exclude_unset=True)
        if not values:
            return project
        updated = await self.repository.update(project, values)
        if self.cache_service is not None:
            await self.repository.session.commit()
            await self.cache_service.invalidate_project_tasks(project_id)
        return updated

    async def delete(self, project_id: int, user: User) -> None:
        project = await self.repository.get(project_id)
        if project is None:
            raise NotFoundException(PROJECT_NOT_FOUND)

        await require_project_access(
            self.workspace_repository,
            project,
            user,
            allowed_roles=(WorkspaceRole.OWNER,),
            check_archived=False,
        )

        await self.repository.delete(project)
        if self.cache_service is not None:
            await self.repository.session.commit()
            await self.cache_service.invalidate_project_tasks(project_id)
