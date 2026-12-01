"""CRUD for FCM tokens and the encrypted service-account credential."""

from sqlalchemy import select
from sqlalchemy.orm import Session

import core.decorators as core_decorators
import push.models as push_models
import push.schema as push_schema


@core_decorators.handle_db_errors
def register_token(
    user_id: int, data: push_schema.PushTokenRegister, db: Session
) -> None:
    """Insert or refresh a device token."""
    stmt = select(push_models.PushToken).where(push_models.PushToken.token == data.token)
    row = db.execute(stmt).scalar_one_or_none()
    if row is None:
        db.add(
            push_models.PushToken(
                user_id=user_id,
                token=data.token,
                platform=data.platform,
            )
        )
    else:
        row.user_id = user_id
        row.platform = data.platform
    db.commit()


@core_decorators.handle_db_errors
def remove_token(user_id: int, token: str, db: Session) -> None:
    stmt = select(push_models.PushToken).where(
        push_models.PushToken.user_id == user_id,
        push_models.PushToken.token == token,
    )
    row = db.execute(stmt).scalar_one_or_none()
    if row is not None:
        db.delete(row)
        db.commit()


@core_decorators.handle_db_errors
def get_user_tokens(user_id: int, db: Session) -> list[str]:
    stmt = select(push_models.PushToken.token).where(push_models.PushToken.user_id == user_id)
    return list(db.execute(stmt).scalars().all())


@core_decorators.handle_db_errors
def delete_invalid_token(token: str, db: Session) -> None:
    stmt = select(push_models.PushToken).where(push_models.PushToken.token == token)
    row = db.execute(stmt).scalar_one_or_none()
    if row is not None:
        db.delete(row)
        db.commit()


@core_decorators.handle_db_errors
def save_credential(ciphertext: str, db: Session) -> None:
    stmt = select(push_models.FirebaseCredential).order_by(push_models.FirebaseCredential.id)
    row = db.execute(stmt).scalars().first()
    if row is None:
        db.add(push_models.FirebaseCredential(ciphertext=ciphertext))
    else:
        row.ciphertext = ciphertext
    db.commit()


@core_decorators.handle_db_errors
def get_credential(db: Session) -> push_models.FirebaseCredential | None:
    stmt = select(push_models.FirebaseCredential).order_by(push_models.FirebaseCredential.id)
    return db.execute(stmt).scalars().first()


@core_decorators.handle_db_errors
def delete_credential(db: Session) -> None:
    row = get_credential(db)
    if row is not None:
        db.delete(row)
        db.commit()
