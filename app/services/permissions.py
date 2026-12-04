from app.core.exceptions import (
    BadRequestException,
    ForbiddenException,
    NotFoundException,
)
from app.core.messages import (
    PROJECT_ARCHIVED,
    PROJECT_FORBIDDEN,
    PROJECT_NOT_FOUND,
    WORKSPACE_FORBIDDEN,
    WORKSPACE_NOT_FOUND,
)
from app.models import Project, User
from app.models.enums import ProjectStatus, UserRole, WorkspaceRole
from app.repositories.workspace import WorkspaceRepository


async def require_workspace_access(
    workspace_repository: WorkspaceRepository,
    workspace_id: int,
    user: User,
    *,
    allowed_roles: tuple[WorkspaceRole, ...] | None = None,
    not_found_message: str = WORKSPACE_NOT_FOUND,
    forbidden_message: str = WORKSPACE_FORBIDDEN,
) -> WorkspaceRole:
    """Validate user membership/role on a workspace. Non-members receive 404."""
    if user.role == UserRole.ADMIN:
        return WorkspaceRole.OWNER

    role = await workspace_repository.get_effective_role(workspace_id, user.id)
    if role is None:
        raise NotFoundException(not_found_message)
    if allowed_roles is not None and role not in allowed_roles:
        raise ForbiddenException(forbidden_message)
    return role


async def require_project_access(
    workspace_repository: WorkspaceRepository,
    project: Project,
    user: User,
    *,
    write: bool = False,
    allowed_roles: tuple[WorkspaceRole, ...] | None = None,
    not_found_message: str = PROJECT_NOT_FOUND,
    forbidden_message: str = PROJECT_FORBIDDEN,
    check_archived: bool = True,
) -> WorkspaceRole:
    """Validate user membership/role on project's workspace. Non-members receive 404."""
    if user.role == UserRole.ADMIN:
        effective_role = WorkspaceRole.OWNER
    else:
        role = await workspace_repository.get_effective_role(
            project.workspace_id, user.id
        )
        if role is None:
            raise NotFoundException(not_found_message)
        if allowed_roles is not None:
            if role not in allowed_roles:
                raise ForbiddenException(forbidden_message)
        elif write and role == WorkspaceRole.VIEWER:
            raise ForbiddenException(forbidden_message)
        effective_role = role

    if write and check_archived and project.status == ProjectStatus.ARCHIVED:
        raise BadRequestException(PROJECT_ARCHIVED)
    return effective_role
