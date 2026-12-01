"""Schemas for the encrypted mobile backup endpoints."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, StrictInt, StrictStr


class MobileBackupUpload(BaseModel):
    """Opaque ciphertext produced by the mobile client."""

    model_config = ConfigDict(extra="forbid")

    ciphertext: StrictStr = Field(
        min_length=1,
        max_length=20_000_000,
        description="Base64 of salt+iv+ciphertext+tag",
    )
    schema_version: StrictInt = Field(
        default=1,
        ge=1,
        le=100,
        description="Backup payload format version",
    )


class MobileBackupRead(BaseModel):
    """Stored backup as returned to the authenticated user."""

    model_config = ConfigDict(from_attributes=True)

    ciphertext: str
    schema_version: int
    algorithm: str
    updated_at: datetime
