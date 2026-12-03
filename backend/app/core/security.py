from datetime import datetime, timedelta, timezone
from typing import Any, Union
import bcrypt
from jose import jwt, JWTError

from app.core.config import settings

MFA_TOKEN_EXPIRE_MINUTES = 5

# Password policy (FR-SA05, E-3, E-7). bcrypt only reads the first 72 bytes, so
# longer passwords would be silently cut; they are refused instead.
PASSWORD_MIN_LENGTH = 8
PASSWORD_MAX_BYTES = 72
PASSWORD_RULES_TEXT = (
    "Use 8 to 72 characters with at least one letter and one number, "
    "and avoid common passwords."
)
_COMMON_PASSWORDS = {
    "password", "password1", "password12", "password123", "password1234", "passw0rd",
    "p@ssword", "p@ssw0rd", "12345678", "123456789", "1234567890", "11111111",
    "00000000", "87654321", "qwerty12", "qwerty123", "qwertyuiop", "1q2w3e4r",
    "1qaz2wsx", "abc12345", "abcd1234", "iloveyou1", "letmein1", "welcome1",
    "welcome123", "admin123", "admin1234", "administrator", "changeme", "changeme1",
    "secret123", "test1234", "football1", "monkey123", "dragon123", "sunshine1",
    "princess1", "trustno1", "worksphere", "worksphere1", "worksphere123",
}


class WeakPasswordError(ValueError):
    """Raised when a new password breaks the policy (a ValueError, so schemas turn it into 422)."""


def validate_password_strength(password: str, email: str | None = None) -> str:
    """Return the password if it meets the policy, else raise WeakPasswordError."""
    if password is None:
        raise WeakPasswordError(PASSWORD_RULES_TEXT)
    if len(password) < PASSWORD_MIN_LENGTH:
        raise WeakPasswordError(f"Password must be at least {PASSWORD_MIN_LENGTH} characters.")
    if len(password.encode("utf-8")) > PASSWORD_MAX_BYTES:
        raise WeakPasswordError(f"Password must be at most {PASSWORD_MAX_BYTES} bytes.")
    if not any(ch.isalpha() for ch in password) or not any(ch.isdigit() for ch in password):
        raise WeakPasswordError("Password must contain at least one letter and one number.")
    lowered = password.lower()
    if lowered in _COMMON_PASSWORDS or len(set(lowered)) < 4:
        raise WeakPasswordError("That password is too common. Choose a less predictable one.")
    if email:
        local = email.split("@", 1)[0].lower()
        if len(local) >= 4 and local in lowered:
            raise WeakPasswordError("Password must not contain your email name.")
    return password


def hash_password(plain_password: str) -> str:
    """Scramble plain-text password using standard bcrypt."""
    # Bcrypt supports passwords up to 72 bytes
    pwd_bytes = plain_password.encode("utf-8")[:72]
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(pwd_bytes, salt).decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plain-text password against a stored bcrypt hash."""
    try:
        pwd_bytes = plain_password.encode("utf-8")[:72]
        hashed_bytes = hashed_password.encode("utf-8")
        return bcrypt.checkpw(pwd_bytes, hashed_bytes)
    except (ValueError, TypeError):
        return False


def create_access_token(data: dict[str, Any], expires_delta: Union[timedelta, None] = None) -> str:
    """Create a signed JWT access token containing subject, email, and user_type."""
    to_encode = data.copy()
    now = datetime.now(timezone.utc)
    if expires_delta:
        expire = now + expires_delta
    else:
        expire = now + timedelta(minutes=settings.access_token_expire_minutes)
    to_encode.update({"exp": expire, "iat": now, "type": "access"})
    return jwt.encode(to_encode, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def create_refresh_token(data: dict[str, Any], expires_delta: Union[timedelta, None] = None) -> str:
    """Create a long-lived JWT refresh token."""
    to_encode = data.copy()
    now = datetime.now(timezone.utc)
    if expires_delta:
        expire = now + expires_delta
    else:
        expire = now + timedelta(days=settings.refresh_token_expire_days)
    to_encode.update({"exp": expire, "iat": now, "type": "refresh"})
    return jwt.encode(to_encode, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def create_mfa_pending_token(data: dict[str, Any], token_type: str = "mfa_pending") -> str:
    """Create an ephemeral JWT token for two-factor challenge or enrolment (5 minutes expiration)."""
    to_encode = data.copy()
    now = datetime.now(timezone.utc)
    expire = now + timedelta(minutes=MFA_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire, "iat": now, "type": token_type})
    return jwt.encode(to_encode, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def decode_token(token: str) -> dict[str, Any]:
    """Decode and validate a JWT token, raising JWTError if invalid or expired."""
    return jwt.decode(token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm])


def token_is_current(payload: dict[str, Any], account: Any) -> bool:
    """False once the account's token_version moved on (logout or password change, E-4)."""
    try:
        issued = int(payload.get("tv", 0) or 0)
    except (TypeError, ValueError):
        return False
    return issued == int(getattr(account, "token_version", 0) or 0)


def revoke_tokens(account: Any) -> None:
    """End every session of this account: tokens issued so far stop working."""
    account.token_version = int(getattr(account, "token_version", 0) or 0) + 1
