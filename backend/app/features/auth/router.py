from fastapi import APIRouter, Depends, Request, Response, HTTPException, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.deps import get_current_user, get_mfa_enrollment_user
from app.db.session import get_db
from app.features.auth.rate_limit import login_rate_limit
from app.features.auth.schemas import (
    LoginRequest,
    LoginResponse,
    TokenResponse,
    RefreshTokenRequest,
    TokenRefreshResponse,
    MfaSetupResponse,
    MfaVerifyRequest,
    MfaLoginRequest,
    MfaStatusResponse,
    MeResponse,
    ChangePasswordRequest,
)
from app.features.auth.service import AuthService
from app.models.user_account import UserAccount

router = APIRouter(prefix="/api/v1/auth", tags=["Authentication"])

REFRESH_COOKIE_NAME = "refresh_token"
REFRESH_COOKIE_PATH = "/api/v1/auth"


def set_refresh_cookie(response: Response, refresh_token: str) -> None:
    """Set the HttpOnly refresh token cookie using the configured security flags."""
    response.set_cookie(
        key=REFRESH_COOKIE_NAME,
        value=refresh_token,
        httponly=True,
        samesite=settings.cookie_samesite,
        secure=settings.cookie_secure,
        max_age=settings.refresh_cookie_max_age,
        path=REFRESH_COOKIE_PATH,
    )


@router.post(
    "/login",
    response_model=LoginResponse,
    status_code=status.HTTP_200_OK,
    summary="Authenticate user (triggers MFA challenge if enabled - US-01, US-31)",
    dependencies=[Depends(login_rate_limit)],
)
def login(
    payload: LoginRequest,
    response: Response,
    request: Request,
    db: Session = Depends(get_db),
) -> LoginResponse:
    """
    Authenticate user credentials.
    - If MFA is enabled on the account, returns an ephemeral mfa_token requiring TOTP completion.
    - If MFA is not enabled, returns access/refresh tokens and sets the secure HttpOnly cookie.
    """
    result = AuthService.authenticate_user(
        db=db,
        email=payload.email,
        password=payload.password,
        ip_address=request.client.host if request.client else None,
    )

    # If MFA challenge or enrolment is required, return immediately without setting session cookie
    if result.mfa_required or result.mfa_setup_required:
        return result

    # Set HttpOnly refresh token cookie on direct success
    if result.refresh_token:
        set_refresh_cookie(response, result.refresh_token)

    return result


@router.post(
    "/mfa/setup",
    response_model=MfaSetupResponse,
    status_code=status.HTTP_200_OK,
    summary="Generate TOTP MFA secret and provisioning URI (US-31)",
)
def setup_mfa(
    enrollment: tuple[UserAccount, str] = Depends(get_mfa_enrollment_user),
    db: Session = Depends(get_db),
) -> MfaSetupResponse:
    """
    Generate a new random TOTP secret for the authenticated user.
    Returns secret key and standard otpauth:// URI to import into authenticator apps.
    """
    current_user, _ = enrollment
    return AuthService.setup_mfa(db=db, user=current_user)


@router.post(
    "/mfa/verify",
    status_code=status.HTTP_200_OK,
    summary="Verify 6-digit TOTP code and enable MFA (US-31)",
)
def verify_mfa(
    payload: MfaVerifyRequest,
    request: Request,
    response: Response,
    enrollment: tuple[UserAccount, str] = Depends(get_mfa_enrollment_user),
    db: Session = Depends(get_db),
):
    """
    Submit a 6-digit TOTP code to confirm authenticator configuration and activate MFA.
    With an mfa_setup token (enforced admin enrolment) this also completes the login.
    """
    current_user, token_type = enrollment
    result = AuthService.verify_and_enable_mfa(
        db=db,
        user=current_user,
        code=payload.code,
        ip_address=request.client.host if request.client else None,
        issue_tokens=token_type == "mfa_setup",
    )
    if result.get("refresh_token"):
        set_refresh_cookie(response, result["refresh_token"])
    return result


@router.post(
    "/mfa/login",
    response_model=TokenResponse,
    status_code=status.HTTP_200_OK,
    summary="Complete two-factor authentication login challenge (US-31)",
    dependencies=[Depends(login_rate_limit)],
)
def mfa_login(
    payload: MfaLoginRequest,
    response: Response,
    request: Request,
    db: Session = Depends(get_db),
) -> TokenResponse:
    """
    Submit ephemeral mfa_token and current 6-digit TOTP code to complete authentication.
    Issues final access token and sets the HttpOnly refresh token cookie.
    """
    tokens = AuthService.complete_mfa_login(
        db=db,
        mfa_token=payload.mfa_token,
        code=payload.code,
        ip_address=request.client.host if request.client else None,
    )

    set_refresh_cookie(response, tokens.refresh_token)

    return tokens


@router.get(
    "/me",
    response_model=MeResponse,
    status_code=status.HTTP_200_OK,
    summary="Get current authenticated user info with employee and team scope",
)
def get_me(
    current_user: UserAccount = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MeResponse:
    """
    Returns the authenticated account plus emp_id, team ids, and active elevated roles.
    """
    return AuthService.get_me_info(db=db, user=current_user)


@router.post(
    "/change-password",
    status_code=status.HTTP_200_OK,
    summary="Change your own password",
)
def change_password(
    payload: ChangePasswordRequest,
    request: Request,
    response: Response,
    current_user: UserAccount = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """
    Replaces the signed-in user's password after checking the current one.
    Also clears a forced change set by an admin or HR.

    Every earlier session is signed out (E-4). This one continues with the new
    access token in the body and a new refresh cookie.
    """
    access_token, refresh_token = AuthService.change_password(
        db=db,
        user=current_user,
        current_password=payload.current_password,
        new_password=payload.new_password,
        ip_address=request.client.host if request.client else None,
    )
    set_refresh_cookie(response, refresh_token)
    return {
        "message": "Password changed.",
        "access_token": access_token,
        "token_type": "bearer",
        "expires_in": settings.access_token_expire_minutes * 60,
    }


@router.get(
    "/mfa/status",
    response_model=MfaStatusResponse,
    status_code=status.HTTP_200_OK,
    summary="Check current user MFA status",
)
def mfa_status(
    current_user: UserAccount = Depends(get_current_user),
) -> MfaStatusResponse:
    """
    Returns whether MFA is currently enabled for the authenticated user.
    """
    return MfaStatusResponse(
        is_mfa_enabled=bool(current_user.is_mfa_enabled),
        email=current_user.email,
    )


@router.post(
    "/refresh",
    response_model=TokenRefreshResponse,
    status_code=status.HTTP_200_OK,
    summary="Refresh access token using HttpOnly cookie or request body",
)
def refresh_token(
    request: Request,
    response: Response,
    payload: RefreshTokenRequest | None = None,
    db: Session = Depends(get_db),
) -> TokenRefreshResponse:
    """
    Obtain a fresh access token using either the HttpOnly cookie or the request body.
    """
    token_str = (
        payload.refresh_token
        if payload and payload.refresh_token
        else request.cookies.get(REFRESH_COOKIE_NAME)
    )

    if not token_str:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token missing from request body and cookies",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return AuthService.refresh_access_token(
        db=db,
        refresh_token=token_str,
    )


@router.post(
    "/logout",
    status_code=status.HTTP_200_OK,
    summary="Log out and clear the HttpOnly refresh cookie",
)
def logout(
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
):
    """
    End the session: revoke the account's tokens (E-4) and clear the HttpOnly refresh cookie.
    The session is found from the refresh cookie or, failing that, the bearer token.
    """
    auth_header = request.headers.get("authorization", "")
    bearer = auth_header[7:].strip() if auth_header.lower().startswith("bearer ") else None
    if not AuthService.revoke_session(db, request.cookies.get(REFRESH_COOKIE_NAME)):
        AuthService.revoke_session(db, bearer)
    response.delete_cookie(
        key=REFRESH_COOKIE_NAME,
        path=REFRESH_COOKIE_PATH,
        secure=settings.cookie_secure,
        samesite=settings.cookie_samesite,
    )
    return {"message": "Logged out successfully"}
