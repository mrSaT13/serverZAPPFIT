"""CRUD for one encrypted backup blob per user."""

from sqlalchemy import select
from sqlalchemy.orm import Session

import core.decorators as core_decorators
import mobile_backup.models as mobile_backup_models
import mobile_backup.schema as mobile_backup_schema


@core_decorators.handle_db_errors
def get_mobile_backup(
    user_id: int, db: Session
) -> mobile_backup_models.UserMobileBackup | None:
    """Return the stored backup for ``user_id``, or None."""
    stmt = select(mobile_backup_models.UserMobileBackup).where(
        mobile_backup_models.UserMobileBackup.user_id == user_id
    )
    return db.execute(stmt).scalar_one_or_none()


@core_decorators.handle_db_errors
def upsert_mobile_backup(
    user_id: int,
    data: mobile_backup_schema.MobileBackupUpload,
    db: Session,
) -> mobile_backup_models.UserMobileBackup:
    """Insert or replace the opaque backup blob for ``user_id``."""
    row = get_mobile_backup(user_id, db)
    if row is None:
        row = mobile_backup_models.UserMobileBackup(user_id=user_id)
        db.add(row)
    row.ciphertext = data.ciphertext
    row.schema_version = data.schema_version
    db.commit()
    db.refresh(row)
    return row


@core_decorators.handle_db_errors
def delete_mobile_backup(user_id: int, db: Session) -> bool:
    """Delete the stored backup. Returns True when a row was removed."""
    row = get_mobile_backup(user_id, db)
    if row is None:
        return False
    db.delete(row)
    db.commit()
    return True
