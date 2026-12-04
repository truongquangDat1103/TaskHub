from sqlalchemy.exc import IntegrityError

from app.core.exceptions import (
    BadRequestException,
    ConflictException,
    NotFoundException,
)
from app.core.messages import (
    LABEL_ALREADY_ATTACHED,
    LABEL_ALREADY_EXISTS,
    LABEL_DIFFERENT_PROJECT,
    LABEL_FORBIDDEN,
    LABEL_NOT_FOUND,
    PROJECT_NOT_FOUND,
    TASK_FORBIDDEN,
    TASK_LABEL_NOT_FOUND,
    TASK_NOT_FOUND,
)
from app.models import Label, Project, Task, User
from app.repositories.label import LabelRepository
from app.repositories.project import ProjectRepository
from app.repositories.task import TaskRepository
from app.repositories.workspace import WorkspaceRepository
from app.schemas.label import (
    LabelCreate,
    LabelPage,
    LabelRead,
    LabelUpdate,
    TaskLabelRead,
)
from app.schemas.pagination import PaginationParams
from app.services.cache import TaskCacheService
from app.services.permissions import require_project_access


class LabelService:
    def __init__(
        self,
        repository: LabelRepository,
        project_repository: ProjectRepository,
        task_repository: TaskRepository,
        workspace_repository: WorkspaceRepository,
        cache_service: TaskCacheService | None = None,
    ) -> None:
        self.repository = repository
        self.project_repository = project_repository
        self.task_repository = task_repository
        self.workspace_repository = workspace_repository
        self.cache_service = cache_service

    async def _require_project(self, project_id: int) -> Project:
        project = await self.project_repository.get(project_id)
        if project is None:
            raise NotFoundException(PROJECT_NOT_FOUND)
        return project

    async def _require_label(self, label_id: int) -> Label:
        label = await self.repository.get(label_id)
        if label is None:
            raise NotFoundException(LABEL_NOT_FOUND)
        return label

    async def _require_task(self, task_id: int) -> Task:
        task = await self.task_repository.get(task_id)
        if task is None:
            raise NotFoundException(TASK_NOT_FOUND)
        return task

    async def create(self, project_id: int, payload: LabelCreate, user: User) -> Label:
        project = await self._require_project(project_id)
        await require_project_access(
            self.workspace_repository, project, user, write=True
        )
        try:
            async with self.repository.session.begin_nested():
                return await self.repository.create(
                    Label(project_id=project_id, name=payload.name, color=payload.color)
                )
        except IntegrityError:
            raise ConflictException(LABEL_ALREADY_EXISTS) from None

    async def list_by_project(
        self, project_id: int, pagination: PaginationParams, user: User
    ) -> LabelPage:
        project = await self._require_project(project_id)
        await require_project_access(
            self.workspace_repository, project, user, write=False
        )
        labels, total = await self.repository.paginate_by_project(
            project_id, pagination=pagination
        )
        return LabelPage(
            items=[LabelRead.model_validate(label) for label in labels],
            total=total,
            page=pagination.page,
            limit=pagination.limit,
        )

    async def update(self, label_id: int, payload: LabelUpdate, user: User) -> Label:
        label = await self._require_label(label_id)
        project = await self._require_project(label.project_id)
        await require_project_access(
            self.workspace_repository,
            project,
            user,
            write=True,
            not_found_message=LABEL_NOT_FOUND,
            forbidden_message=LABEL_FORBIDDEN,
        )
        values = payload.model_dump(exclude_unset=True)
        if not values:
            return label
        try:
            async with self.repository.session.begin_nested():
                updated = await self.repository.update(label, values)
        except IntegrityError:
            raise ConflictException(LABEL_ALREADY_EXISTS) from None
        if self.cache_service is not None:
            await self.repository.session.commit()
            await self.cache_service.invalidate_project_tasks(label.project_id)
        return updated

    async def delete(self, label_id: int, user: User) -> None:
        label = await self._require_label(label_id)
        project = await self._require_project(label.project_id)
        await require_project_access(
            self.workspace_repository,
            project,
            user,
            write=True,
            not_found_message=LABEL_NOT_FOUND,
            forbidden_message=LABEL_FORBIDDEN,
        )
        project_id = label.project_id
        await self.repository.delete(label)
        if self.cache_service is not None:
            await self.repository.session.commit()
            await self.cache_service.invalidate_project_tasks(project_id)

    async def list_for_task(self, task_id: int, user: User) -> list[Label]:
        task = await self._require_task(task_id)
        project = await self._require_project(task.project_id)
        await require_project_access(
            self.workspace_repository,
            project,
            user,
            write=False,
            not_found_message=TASK_NOT_FOUND,
            forbidden_message=TASK_FORBIDDEN,
        )
        return await self.repository.list_for_task(task_id)

    async def attach_to_task(
        self, task_id: int, label_id: int, user: User
    ) -> TaskLabelRead:
        task = await self._require_task(task_id)
        project = await self._require_project(task.project_id)
        await require_project_access(
            self.workspace_repository,
            project,
            user,
            write=True,
            not_found_message=TASK_NOT_FOUND,
            forbidden_message=TASK_FORBIDDEN,
        )
        label = await self._require_label(label_id)
        if label.project_id != task.project_id:
            raise BadRequestException(LABEL_DIFFERENT_PROJECT)
        try:
            async with self.repository.session.begin_nested():
                await self.repository.attach_to_task(task_id, label_id)
        except IntegrityError:
            raise ConflictException(LABEL_ALREADY_ATTACHED) from None
        if self.cache_service is not None:
            await self.repository.session.commit()
            await self.cache_service.invalidate_project_tasks(task.project_id)
        return TaskLabelRead(
            task_id=task.id,
            label_id=label.id,
            name=label.name,
            color=label.color,
        )

    async def detach_from_task(self, task_id: int, label_id: int, user: User) -> None:
        task = await self._require_task(task_id)
        project = await self._require_project(task.project_id)
        await require_project_access(
            self.workspace_repository,
            project,
            user,
            write=True,
            not_found_message=TASK_NOT_FOUND,
            forbidden_message=TASK_FORBIDDEN,
        )
        detached = await self.repository.detach_from_task(task_id, label_id)
        if not detached:
            raise NotFoundException(TASK_LABEL_NOT_FOUND)
        if self.cache_service is not None:
            await self.repository.session.commit()
            await self.cache_service.invalidate_project_tasks(task.project_id)
