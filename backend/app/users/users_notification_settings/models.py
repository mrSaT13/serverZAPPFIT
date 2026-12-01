"""User notification settings database model."""

from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship

from core.database import Base

if TYPE_CHECKING:
    from users.users.models import Users


class UsersNotificationSettings(Base):
    """Per-user notification category toggles."""

    __tablename__ = "users_notification_settings"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
        comment="User ID that the notification settings belong to",
    )

    social_enabled: Mapped[bool] = mapped_column(
        default=True, nullable=False, comment="Social notifications"
    )
    training_enabled: Mapped[bool] = mapped_column(
        default=True, nullable=False, comment="Training/progress notifications"
    )
    gear_enabled: Mapped[bool] = mapped_column(
        default=True, nullable=False, comment="Gear notifications"
    )
    service_enabled: Mapped[bool] = mapped_column(
        default=True, nullable=False, comment="Service notifications"
    )
    security_enabled: Mapped[bool] = mapped_column(
        default=True, nullable=False, comment="Security notifications"
    )

    users: Mapped["Users"] = relationship(back_populates="users_notification_settings")
