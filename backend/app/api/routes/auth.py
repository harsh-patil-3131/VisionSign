from fastapi import APIRouter, status

from app.core.deps import DB, CurrentUser
from app.schemas.auth import (
    AuthResponse,
    ChangePasswordRequest,
    EmailRequest,
    LoginRequest,
    MessageOut,
    RefreshRequest,
    RegisterRequest,
    ResetPasswordRequest,
    TokenRequest,
    UpdateProfileRequest,
    UserOut,
)
from app.services import auth_service

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


@router.post("/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def register(body: RegisterRequest, db: DB):
    """Create an account. A verification link is emailed (or logged in development)."""
    user, tokens = auth_service.register(db, body)
    return AuthResponse(user=UserOut.model_validate(user), tokens=tokens)


@router.post("/login", response_model=AuthResponse)
def login(body: LoginRequest, db: DB):
    """Log in with email or username. Returns a 24 h access JWT and a refresh token."""
    user = auth_service.authenticate(db, body.identifier, body.password)
    return AuthResponse(user=UserOut.model_validate(user), tokens=auth_service.issue_tokens(db, user))


@router.post("/refresh", response_model=AuthResponse)
def refresh(body: RefreshRequest, db: DB):
    """Exchange a refresh token for a new token pair (the old refresh token is revoked)."""
    user, tokens = auth_service.refresh(db, body.refresh_token)
    return AuthResponse(user=UserOut.model_validate(user), tokens=tokens)


@router.post("/logout", response_model=MessageOut)
def logout(body: RefreshRequest, db: DB):
    auth_service.logout(db, body.refresh_token)
    return MessageOut(message="Logged out")


@router.get("/me", response_model=UserOut)
def me(user: CurrentUser):
    return user


@router.patch("/me", response_model=UserOut)
def update_me(body: UpdateProfileRequest, user: CurrentUser, db: DB):
    user.display_name = body.display_name
    db.commit()
    return user


@router.post("/change-password", response_model=MessageOut)
def change_password(body: ChangePasswordRequest, user: CurrentUser, db: DB):
    """Change password. All sessions (refresh tokens) are revoked; the client must log in again."""
    auth_service.change_password(db, user, body.current_password, body.new_password)
    return MessageOut(message="Password changed. Please log in again.")


@router.post("/verify-email/request", response_model=MessageOut)
def request_verification(user: CurrentUser, db: DB):
    if user.is_verified:
        return MessageOut(message="Email is already verified")
    auth_service.request_verification(db, user)
    return MessageOut(message="Verification email sent")


@router.post("/verify-email/confirm", response_model=UserOut)
def confirm_verification(body: TokenRequest, db: DB):
    return auth_service.confirm_verification(db, body.token)


@router.post("/password/forgot", response_model=MessageOut)
def forgot_password(body: EmailRequest, db: DB):
    auth_service.forgot_password(db, body.email)
    return MessageOut(message="If an account exists for this email, a reset link has been sent")


@router.post("/password/reset", response_model=MessageOut)
def reset_password(body: ResetPasswordRequest, db: DB):
    auth_service.reset_password(db, body.token, body.new_password)
    return MessageOut(message="Password has been reset. Please log in.")
