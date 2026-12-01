"""User notification settings schemas."""

from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictInt


class UsersNotificationSettingsBase(BaseModel):
    """Base schema for notification category toggles."""

    social_enabled: StrictBool = Field(default=True, description="Social notifications")
    training_enabled: StrictBool = Field(default=True, description="Training/progress notifications")
    gear_enabled: StrictBool = Field(default=True, description="Gear notifications")
    service_enabled: StrictBool = Field(default=True, description="Service notifications")
    security_enabled: StrictBool = Field(default=True, description="Security notifications")

    model_config = ConfigDict(
        from_attributes=True,
        extra="forbid",
        validate_assignment=True,
    )


class UsersNotificationSettingsUpdate(UsersNotificationSettingsBase):
    """Schema for updating notification settings."""


class UsersNotificationSettingsRead(UsersNotificationSettingsBase):
    """Schema for reading notification settings."""

    id: StrictInt = Field(..., ge=1, description="Notification settings ID")
    user_id: StrictInt = Field(..., ge=1, description="User ID")
