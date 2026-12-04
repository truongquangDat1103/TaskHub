from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.constants import DEFAULT_PAGE_SIZE
from app.models import Project, Task, Workspace, WorkspaceMember
from app.models.enums import TaskPriority, TaskStatus
from app.repositories.base import BaseRepository


class TaskRepository(BaseRepository[Task]):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(Task, session)

    async def get(self, identifier: int) -> Task | None:
        statement = (
            select(Task).options(selectinload(Task.labels)).where(Task.id == identifier)
        )
        return await self.session.scalar(statement)

    async def create(self, instance: Task) -> Task:
        self.session.add(instance)
        await self.session.flush()
        created = await self.get(instance.id)
        assert created is not None
        return created

    async def update(self, instance: Task, values: Any) -> Task:
        await super().update(instance, values)
        updated = await self.get(instance.id)
        assert updated is not None
        return updated

    async def search(
        self,
        *,
        user_id: int | None = None,
        is_admin: bool = False,
        q: str | None = None,
        project_id: int | None = None,
        status: TaskStatus | None = None,
        priority: TaskPriority | None = None,
        assignee_id: int | None = None,
        page: int = 1,
        limit: int = DEFAULT_PAGE_SIZE,
    ) -> tuple[list[Task], int]:
        filters: list[Any] = []
        if not is_admin and user_id is not None:
            accessible_projects = (
                select(Project.id)
                .join(Workspace, Project.workspace_id == Workspace.id)
                .where(
                    or_(
                        Workspace.owner_id == user_id,
                        Workspace.members.any(WorkspaceMember.user_id == user_id),
                    )
                )
            )
            filters.append(Task.project_id.in_(accessible_projects))
        if q is not None:
            filters.append(Task.title.icontains(q, autoescape=True))
        if project_id is not None:
            filters.append(Task.project_id == project_id)
        if status is not None:
            filters.append(Task.status == status)
        if priority is not None:
            filters.append(Task.priority == priority)
        if assignee_id is not None:
            filters.append(Task.assignee_id == assignee_id)

        count_stmt = select(func.count()).select_from(Task).where(*filters)
        total = (await self.session.execute(count_stmt)).scalar_one()

        statement = (
            select(Task)
            .options(selectinload(Task.labels))
            .where(*filters)
            .order_by(Task.id)
            .offset((page - 1) * limit)
            .limit(limit)
        )
        items = list(await self.session.scalars(statement))
        return items, total
