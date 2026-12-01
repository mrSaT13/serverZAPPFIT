"""Encrypted mobile backup storage model.

The server keeps only an opaque ciphertext blob produced by the mobile
client. It has no access to the encryption passphrase and can never read
the user's settings or secrets.
"""

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from core.database import Base

if TYPE_CHECKING:
    from users.users.models import Users


class UserMobileBackup(Base):
    """One encrypted backup blob per user."""

    __tablename__ = "user_mobile_backups"

    id: Mapped[int] = mapped_column(
        primary_key=True,
        autoincrement=True,
    )
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
        comment="User ID that owns this backup",
    )
    schema_version: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=1,
        server_default="1",
        comment="Backup payload format version",
    )
    ciphertext: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        comment="Client-side encrypted JSON (base64)",
    )
    algorithm: Mapped[str] = mapped_column(
        String(40),
        nullable=False,
        default="AES-256-GCM+PBKDF2-SHA256",
        server_default="AES-256-GCM+PBKDF2-SHA256",
        comment="Encryption format hint for the client",
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        comment="Last time the backup was uploaded",
    )
