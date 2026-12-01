"""User notification settings API routes."""

from collections.abc import Callable
from typing import Annotated

from fastapi import APIRouter, Depends, Security, status
from sqlalchemy.orm import Session

import auth.dependencies as auth_dependencies
import core.database as core_database
import users.users_notification_settings.crud as crud
import users.users_notification_settings.schema as schema

router = APIRouter()


@router.get("", response_model=schema.UsersNotificationSettingsRead)
async def get_notification_settings(
    _check_scopes: Annotated[
        Callable, Security(auth_dependencies.check_auth_scopes, scopes=["profile"])
    ],
    token_user_id: Annotated[int, Depends(auth_dependencies.get_user_id_from_auth)],
    db: Annotated[Session, Depends(core_database.get_db)],
) -> schema.UsersNotificationSettingsRead:
    return crud.get_or_create_user_notification_settings(token_user_id, db)


@router.put("", response_model=schema.UsersNotificationSettingsRead)
async def update_notification_settings(
    data: schema.UsersNotificationSettingsUpdate,
    _check_scopes: Annotated[
        Callable, Security(auth_dependencies.check_auth_scopes, scopes=["profile"])
    ],
    token_user_id: Annotated[int, Depends(auth_dependencies.get_user_id_from_auth)],
    db: Annotated[Session, Depends(core_database.get_db)],
) -> schema.UsersNotificationSettingsRead:
    return crud.update_user_notification_settings(token_user_id, data, db)
