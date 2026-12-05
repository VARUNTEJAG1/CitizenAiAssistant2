import uuid
from datetime import date
from typing import Literal

from pydantic import BaseModel, Field, model_validator

from app.schemas.common import ORMModel

Language = Literal["en", "te"]


class RegisterRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=150)
    email: str | None = Field(default=None, max_length=255, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    phone: str | None = Field(default=None, max_length=20)
    preferred_language: Language = "en"
    password: str | None = Field(default=None, min_length=8, max_length=128)

    @model_validator(mode="after")
    def need_contact(self):
        if not self.email and not self.phone:
            raise ValueError("Provide an email or a phone number")
        return self


class OtpRequest(BaseModel):
    identifier: str = Field(min_length=3, max_length=255)


class OtpVerify(BaseModel):
    identifier: str = Field(min_length=3, max_length=255)
    code: str = Field(min_length=6, max_length=6, pattern=r"^\d{6}$")


class OtpIssued(BaseModel):
    message: str
    delivery: str  # SANDBOX_SIMULATED until a real SMS/email provider is wired in
    dev_otp: str | None = None  # only when OTP_DEV_ECHO=true


class UserOut(ORMModel):
    id: uuid.UUID
    full_name: str
    email: str | None
    phone: str | None
    role: str
    preferred_language: str
    is_verified: bool
    is_active: bool


class UserUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=150)
    preferred_language: Language | None = None


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class ProfileIn(BaseModel):
    date_of_birth: date | None = None
    gender: str | None = Field(default=None, max_length=20)
    address_line: str | None = Field(default=None, max_length=255)
    district: str | None = Field(default=None, max_length=100)
    state: str | None = Field(default=None, max_length=100)
    pincode: str | None = Field(default=None, pattern=r"^\d{6}$")


class ProfileOut(ORMModel, ProfileIn):
    pass


class LoginRequest(BaseModel):
    identifier: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=1, max_length=128)


class ChangePassword(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)


class ResetPassword(BaseModel):
    new_password: str = Field(min_length=8, max_length=128)
