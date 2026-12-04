from app.core.exceptions import (
    ForbiddenException,
    NotFoundException,
)
from app.core.messages import (
    COMMENT_FORBIDDEN,
    COMMENT_NOT_FOUND,
    PROJECT_NOT_FOUND,
    TASK_NOT_FOUND,
)
from app.models import Comment, Project, Task, User
from app.models.enums import WorkspaceRole
from app.repositories.comment import CommentRepository
from app.repositories.project import ProjectRepository
from app.repositories.task import TaskRepository
from app.repositories.workspace import WorkspaceRepository
from app.schemas.comment import CommentCreate, CommentPage, CommentRead, CommentUpdate
from app.schemas.pagination import PaginationParams
from app.services.permissions import require_project_access


class CommentPolicy:
    @staticmethod
    def can_update(user: User, comment: Comment, role: WorkspaceRole) -> bool:
        return role != WorkspaceRole.VIEWER and comment.author_id == user.id

    @staticmethod
    def can_delete(user: User, comment: Comment, role: WorkspaceRole) -> bool:
        if role == WorkspaceRole.OWNER:
            return True
        return role != WorkspaceRole.VIEWER and comment.author_id == user.id


class CommentService:
    def __init__(
        self,
        repository: CommentRepository,
        task_repository: TaskRepository,
        project_repository: ProjectRepository,
        workspace_repository: WorkspaceRepository,
    ) -> None:
        self.repository = repository
        self.task_repository = task_repository
        self.project_repository = project_repository
        self.workspace_repository = workspace_repository

    async def _require_task_and_project(self, task_id: int) -> tuple[Task, Project]:
        task = await self.task_repository.get(task_id)
        if task is None:
            raise NotFoundException(TASK_NOT_FOUND)
        project = await self.project_repository.get(task.project_id)
        if project is None:
            raise NotFoundException(PROJECT_NOT_FOUND)
        return task, project

    async def create(self, task_id: int, payload: CommentCreate, user: User) -> Comment:
        _, project = await self._require_task_and_project(task_id)
        await require_project_access(
            self.workspace_repository,
            project,
            user,
            write=True,
            not_found_message=TASK_NOT_FOUND,
            forbidden_message=COMMENT_FORBIDDEN,
        )
        return await self.repository.create(
            Comment(task_id=task_id, author_id=user.id, content=payload.content)
        )

    async def list_by_task(
        self, task_id: int, pagination: PaginationParams, user: User
    ) -> CommentPage:
        _, project = await self._require_task_and_project(task_id)
        await require_project_access(
            self.workspace_repository,
            project,
            user,
            write=False,
            not_found_message=TASK_NOT_FOUND,
            forbidden_message=COMMENT_FORBIDDEN,
        )
        comments, total = await self.repository.paginate_by_task(
            task_id, pagination=pagination
        )
        return CommentPage(
            items=[CommentRead.model_validate(c) for c in comments],
            total=total,
            page=pagination.page,
            limit=pagination.limit,
        )

    async def update(
        self, comment_id: int, payload: CommentUpdate, user: User
    ) -> Comment:
        comment = await self.repository.get(comment_id)
        if comment is None:
            raise NotFoundException(COMMENT_NOT_FOUND)
        _, project = await self._require_task_and_project(comment.task_id)
        effective_role = await require_project_access(
            self.workspace_repository,
            project,
            user,
            write=True,
            not_found_message=COMMENT_NOT_FOUND,
            forbidden_message=COMMENT_FORBIDDEN,
        )
        if not CommentPolicy.can_update(user, comment, effective_role):
            raise ForbiddenException(COMMENT_FORBIDDEN)
        return await self.repository.update(comment, {"content": payload.content})

    async def delete(self, comment_id: int, user: User) -> None:
        comment = await self.repository.get(comment_id)
        if comment is None:
            raise NotFoundException(COMMENT_NOT_FOUND)
        _, project = await self._require_task_and_project(comment.task_id)
        effective_role = await require_project_access(
            self.workspace_repository,
            project,
            user,
            write=True,
            not_found_message=COMMENT_NOT_FOUND,
            forbidden_message=COMMENT_FORBIDDEN,
        )
        if not CommentPolicy.can_delete(user, comment, effective_role):
            raise ForbiddenException(COMMENT_FORBIDDEN)
        await self.repository.delete(comment)
