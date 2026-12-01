"""Push token registration and Firebase credential endpoints."""

import json
from collections.abc import Callable
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Security, status
from sqlalchemy.orm import Session

import auth.dependencies as auth_dependencies
import core.cryptography as core_cryptography
import core.database as core_database
import push.crud as push_crud
import push.schema as push_schema
import push.utils as push_utils

router = APIRouter()


@router.post("/token", status_code=status.HTTP_204_NO_CONTENT)
async def register_push_token(
    data: push_schema.PushTokenRegister,
    token_user_id: Annotated[int, Depends(auth_dependencies.get_user_id_from_auth)],
    db: Annotated[Session, Depends(core_database.get_db)],
) -> None:
    """Register (or refresh) an FCM token for the authenticated user."""
    push_crud.register_token(token_user_id, data, db)


@router.post("/token/remove", status_code=status.HTTP_204_NO_CONTENT)
async def remove_push_token(
    data: push_schema.PushTokenRegister,
    token_user_id: Annotated[int, Depends(auth_dependencies.get_user_id_from_auth)],
    db: Annotated[Session, Depends(core_database.get_db)],
) -> None:
    """Forget one FCM token (logout/uninstall cleanup)."""
    push_crud.remove_token(token_user_id, data.token, db)


@router.post("/test", status_code=status.HTTP_200_OK)
async def send_test_push(
    token_user_id: Annotated[int, Depends(auth_dependencies.get_user_id_from_auth)],
    db: Annotated[Session, Depends(core_database.get_db)],
) -> dict[str, object]:
    """Send a test push to every registered device of the current user."""
    try:
        result = push_utils.send_push_notification(
            token_user_id,
            0,
            {},
            0,
            db,
        )
    except Exception as err:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Push failed: {err}",
        ) from err
    return result


@router.get("/credentials/status", response_model=push_schema.PushCredentialStatus)
async def credential_status(
    _check_scopes: Annotated[
        Callable,
        Security(auth_dependencies.check_scopes, scopes=["server_settings:read"]),
    ],
    db: Annotated[Session, Depends(core_database.get_db)],
) -> push_schema.PushCredentialStatus:
    """Whether a Firebase service account was configured (never returns the key)."""
    row = push_crud.get_credential(db)
    return push_schema.PushCredentialStatus(
        configured=row is not None,
        updated_at=row.updated_at.isoformat() if row is not None else None,
    )


@router.put("/credentials", status_code=status.HTTP_204_NO_CONTENT)
async def put_credentials(
    data: push_schema.PushCredentialUpload,
    _check_scopes: Annotated[
        Callable,
        Security(auth_dependencies.check_scopes, scopes=["server_settings:write"]),
    ],
    db: Annotated[Session, Depends(core_database.get_db)],
) -> None:
    """Store the encrypted service account. The plaintext is never returned."""
    try:
        parsed = json.loads(data.credentials_json)
    except json.JSONDecodeError as err:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="credentials_json must be valid JSON",
        ) from err
    if not isinstance(parsed, dict) or parsed.get("type") != "service_account":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail='Firebase service account JSON must have "type": "service_account"',
        )
    missing = [
        key
        for key in ("project_id", "private_key", "client_email")
        if not parsed.get(key)
    ]
    if missing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Service account JSON missing fields: {', '.join(missing)}",
        )

    encrypted = core_cryptography.encrypt_token_fernet(data.credentials_json)
    if encrypted is None:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not encrypt credentials",
        )
    push_crud.save_credential(encrypted, db)
    push_utils._firebase_app = None


@router.delete("/credentials", status_code=status.HTTP_204_NO_CONTENT)
async def delete_credentials(
    _check_scopes: Annotated[
        Callable,
        Security(auth_dependencies.check_scopes, scopes=["server_settings:write"]),
    ],
    db: Annotated[Session, Depends(core_database.get_db)],
) -> None:
    push_crud.delete_credential(db)
