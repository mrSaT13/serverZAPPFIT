"""Encrypted mobile-backup endpoints under ``/profile/mobile-backup``.

The server never sees the plaintext: it only stores and returns an opaque
ciphertext blob produced by the Flutter client with the user's passphrase.
"""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

import auth.dependencies as auth_dependencies
import core.database as core_database
import mobile_backup.crud as mobile_backup_crud
import mobile_backup.schema as mobile_backup_schema

router = APIRouter()


@router.get("", response_model=mobile_backup_schema.MobileBackupRead)
async def get_mobile_backup(
    token_user_id: Annotated[int, Depends(auth_dependencies.get_user_id_from_auth)],
    db: Annotated[Session, Depends(core_database.get_db)],
) -> mobile_backup_schema.MobileBackupRead:
    """Return the encrypted backup blob, or 404 when none was uploaded."""
    row = mobile_backup_crud.get_mobile_backup(token_user_id, db)
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No mobile backup found",
        )
    return mobile_backup_schema.MobileBackupRead.model_validate(row)


@router.put("", response_model=mobile_backup_schema.MobileBackupRead)
async def put_mobile_backup(
    data: mobile_backup_schema.MobileBackupUpload,
    token_user_id: Annotated[int, Depends(auth_dependencies.get_user_id_from_auth)],
    db: Annotated[Session, Depends(core_database.get_db)],
) -> mobile_backup_schema.MobileBackupRead:
    """Create or replace the encrypted backup blob for the current user."""
    row = mobile_backup_crud.upsert_mobile_backup(token_user_id, data, db)
    return mobile_backup_schema.MobileBackupRead.model_validate(row)


@router.delete("", status_code=status.HTTP_204_NO_CONTENT)
async def delete_mobile_backup(
    token_user_id: Annotated[int, Depends(auth_dependencies.get_user_id_from_auth)],
    db: Annotated[Session, Depends(core_database.get_db)],
) -> None:
    """Remove the stored backup (e.g. after a successful restore)."""
    mobile_backup_crud.delete_mobile_backup(token_user_id, db)
