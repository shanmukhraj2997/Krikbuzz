"""Authentication request/response schemas."""

from pydantic import BaseModel, ConfigDict, Field, field_validator


def _validate_basic_email(value: str) -> str:
    v = value.strip().lower()
    if "@" not in v or v.startswith("@") or v.endswith("@"):
        raise ValueError("Please enter a valid email address.")
    local, domain = v.rsplit("@", 1)
    if not local or "." not in domain or " " in v:
        raise ValueError("Please enter a valid email address.")
    return v


class SignupRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")

    email: str = Field(..., min_length=5, max_length=255)
    password: str = Field(..., min_length=6, max_length=128)
    name: str = Field(..., min_length=2, max_length=100)

    @field_validator("email")
    @classmethod
    def check_email(cls, v: str) -> str:
        return _validate_basic_email(v)


class LoginRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=255)
    password: str = Field(..., min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def check_email(cls, v: str) -> str:
        return _validate_basic_email(v)


class UserPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    email: str
    role: str


class AuthResponse(BaseModel):
    token: str
    user: UserPublic
