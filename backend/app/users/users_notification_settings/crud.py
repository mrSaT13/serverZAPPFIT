"""CRUD operations for user notification settings."""

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

import core.decorators as core_decorators
import users.users_notification_settings.models as models
import users.users_notification_settings.schema as schema


def _transform(row: models.UsersNotificationSettings) -> schema.UsersNotificationSettingsRead:
    return schema.UsersNotificationSettingsRead.model_validate(row)


@core_decorators.handle_db_errors
def get_or_create_user_notification_settings(
    user_id: int, db: Session
) -> schema.UsersNotificationSettingsRead:
    stmt = select(models.UsersNotificationSettings).where(
        models.UsersNotificationSettings.user_id == user_id
    )
    row = db.execute(stmt).scalar_one_or_none()
    if row is not None:
        return _transform(row)
    try:
        row = models.UsersNotificationSettings(user_id=user_id)
        db.add(row)
        db.commit()
        db.refresh(row)
        return _transform(row)
    except IntegrityError:
        db.rollback()
        row = db.execute(stmt).scalar_one_or_none()
        if row is None:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Could not create notification settings",
            )
        return _transform(row)


@core_decorators.handle_db_errors
def update_user_notification_settings(
    user_id: int,
    data: schema.UsersNotificationSettingsUpdate,
    db: Session,
) -> schema.UsersNotificationSettingsRead:
    stmt = select(models.UsersNotificationSettings).where(
        models.UsersNotificationSettings.user_id == user_id
    )
    row = db.execute(stmt).scalar_one_or_none()
    if row is None:
        row = models.UsersNotificationSettings(user_id=user_id)
        db.add(row)
        db.flush()
    for key, value in data.model_dump(exclude_unset=True).items():
        setattr(row, key, value)
    db.commit()
    db.refresh(row)
    return _transform(row)


@core_decorators.handle_db_errors
def is_category_enabled(user_id: int, category: str, db: Session) -> bool:
    stmt = select(models.UsersNotificationSettings).where(
        models.UsersNotificationSettings.user_id == user_id
    )
    row = db.execute(stmt).scalar_one_or_none()
    if row is None:
        return True
    return bool(getattr(row, f"{category}_enabled", True))
