from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Comment
from app.repositories.base import BaseRepository
from app.schemas.pagination import PaginationParams


class CommentRepository(BaseRepository[Comment]):
    def __init__(self, session: AsyncSession) -> None:
        super().__init__(Comment, session)

    async def paginate_by_task(
        self,
        task_id: int,
        *,
        pagination: PaginationParams | None = None,
    ) -> tuple[list[Comment], int]:
        return await self.paginate(
            Comment.task_id == task_id,
            pagination=pagination,
            order_by=(Comment.created_at, Comment.id),
        )
