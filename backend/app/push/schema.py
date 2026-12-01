"""Schemas for push-token registration and credential upload."""

from pydantic import BaseModel, ConfigDict, Field, StrictStr


class PushTokenRegister(BaseModel):
    model_config = ConfigDict(extra="forbid")

    token: StrictStr = Field(min_length=10, max_length=512)
    platform: StrictStr = Field(default="android", max_length=20)


class PushCredentialUpload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    credentials_json: StrictStr = Field(
        min_length=10,
        max_length=2_000_000,
        description="Firebase service account JSON, write-only",
    )


class PushCredentialStatus(BaseModel):
    configured: bool
    updated_at: str | None = None
