"""Database models for FCM device tokens and the encrypted admin credential."""

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from core.database import Base


class PushToken(Base):
    """One FCM registration token for a user device."""

    __tablename__ = "push_tokens"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    token: Mapped[str] = mapped_column(String(length=512), nullable=False, unique=True)
    platform: Mapped[str] = mapped_column(
        String(length=20), nullable=False, server_default="android"
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class FirebaseCredential(Base):
    """Single encrypted Firebase service-account JSON (never returned via API)."""

    __tablename__ = "firebase_credentials"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    ciphertext: Mapped[str] = mapped_column(Text, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
