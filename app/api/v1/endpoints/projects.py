from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status

from app.api.params import ProjectID, WorkspaceID
from app.core.dependencies import CurrentUserDep, get_project_service
from app.core.messages import (
    NOT_AUTHENTICATED,
    PROJECT_FORBIDDEN,
    PROJECT_NOT_FOUND,
    WORKSPACE_FORBIDDEN,
    WORKSPACE_NOT_FOUND,
)
from app.schemas.project import (
    ProjectCreate,
    ProjectPage,
    ProjectQuery,
    ProjectRead,
    ProjectUpdate,
)
from app.services.project import ProjectService

router = APIRouter(tags=["Projects"])
ProjectServiceDep = Annotated[ProjectService, Depends(get_project_service)]


@router.post(
    "/workspaces/{workspace_id}/projects",
    response_model=ProjectRead,
    status_code=status.HTTP_201_CREATED,
    summary="Create a project in workspace",
    responses={
        401: {"description": NOT_AUTHENTICATED},
        403: {"description": f"{WORKSPACE_FORBIDDEN} / {PROJECT_FORBIDDEN}"},
        404: {"description": WORKSPACE_NOT_FOUND},
    },
)
async def create_project(
    workspace_id: WorkspaceID,
    payload: ProjectCreate,
    current_user: CurrentUserDep,
    service: ProjectServiceDep,
) -> ProjectRead:
    project = await service.create(workspace_id, payload, current_user)
    return ProjectRead.model_validate(project)


@router.get(
    "/workspaces/{workspace_id}/projects",
    response_model=ProjectPage,
    summary="List projects in workspace",
    responses={
        401: {"description": NOT_AUTHENTICATED},
        403: {"description": WORKSPACE_FORBIDDEN},
        404: {"description": WORKSPACE_NOT_FOUND},
    },
)
async def list_workspace_projects(
    workspace_id: WorkspaceID,
    query: Annotated[ProjectQuery, Query()],
    current_user: CurrentUserDep,
    service: ProjectServiceDep,
) -> ProjectPage:
    return await service.list_by_workspace(workspace_id, query, current_user)


@router.get(
    "/projects/{project_id}",
    response_model=ProjectRead,
    summary="Get project details",
    responses={
        401: {"description": NOT_AUTHENTICATED},
        403: {"description": PROJECT_FORBIDDEN},
        404: {"description": PROJECT_NOT_FOUND},
    },
)
async def get_project(
    project_id: ProjectID,
    current_user: CurrentUserDep,
    service: ProjectServiceDep,
) -> ProjectRead:
    project = await service.get(project_id, current_user)
    return ProjectRead.model_validate(project)


@router.patch(
    "/projects/{project_id}",
    response_model=ProjectRead,
    summary="Update project details or archive status",
    responses={
        401: {"description": NOT_AUTHENTICATED},
        403: {"description": PROJECT_FORBIDDEN},
        404: {"description": PROJECT_NOT_FOUND},
    },
)
async def update_project(
    project_id: ProjectID,
    payload: ProjectUpdate,
    current_user: CurrentUserDep,
    service: ProjectServiceDep,
) -> ProjectRead:
    project = await service.update(project_id, payload, current_user)
    return ProjectRead.model_validate(project)


@router.delete(
    "/projects/{project_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete project",
    responses={
        401: {"description": NOT_AUTHENTICATED},
        403: {"description": PROJECT_FORBIDDEN},
        404: {"description": PROJECT_NOT_FOUND},
    },
)
async def delete_project(
    project_id: ProjectID,
    current_user: CurrentUserDep,
    service: ProjectServiceDep,
) -> Response:
    await service.delete(project_id, current_user)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
