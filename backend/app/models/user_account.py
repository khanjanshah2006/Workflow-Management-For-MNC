import uuid
from sqlalchemy import Column, String, Boolean, DateTime, Integer, func, Enum
from sqlalchemy.dialects.postgresql import UUID
from app.db.base import Base
from app.models.enums import UserType


class UserAccount(Base):
    __tablename__ = "user_account"

    account_id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email = Column(String(255), unique=True, nullable=False, index=True)
    password_hash = Column(String(255), nullable=False)
    user_type = Column(Enum(UserType, name="user_type_enum"), nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    last_login_at = Column(DateTime(timezone=True), nullable=True)
    mfa_secret = Column(String(64), nullable=True)
    is_mfa_enabled = Column(Boolean, default=False, nullable=False)
    failed_login_count = Column(Integer, default=0, server_default="0", nullable=False)
    locked_until = Column(DateTime(timezone=True), nullable=True)
    # Set when an admin or HR chooses the password (new account or reset);
    # the user must pick their own before using the app.
    must_change_password = Column(Boolean, default=False, server_default="false", nullable=False)
    # Bumped on logout and password change; tokens carry it as "tv", and a token
    # with an older value is refused, so those sessions end at once (E-4).
    token_version = Column(Integer, default=0, server_default="0", nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
