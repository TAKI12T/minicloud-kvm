from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Request
)

from fastapi.security import (
    HTTPBearer,
    HTTPAuthorizationCredentials
)

from pydantic import BaseModel, Field, SecretStr

from backend.auth import (
    authenticate,
    issue_token,
    verify_token,
    TOKEN_MINUTES
)


router = APIRouter(
    prefix="/api/auth",
    tags=["Authentication"]
)

security = HTTPBearer(auto_error=False)


class LoginRequest(BaseModel):
    username: str = Field(
        min_length=3,
        max_length=32
    )

    password: SecretStr = Field(
        min_length=1,
        max_length=128
    )


def unauthorized():
    return HTTPException(
        status_code=401,
        detail="Authentification invalide",
        headers={"WWW-Authenticate": "Bearer"}
    )


def get_current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials = Depends(security)
):
    if credentials is None:
        raise unauthorized()

    user = verify_token(credentials.credentials)

    if user is None:
        raise unauthorized()

    request.state.actor = user["username"]

    return user


def require_admin(
    user: dict = Depends(get_current_user)
):
    if user["role"] != "admin":
        raise HTTPException(
            status_code=403,
            detail="Permissions insuffisantes"
        )

    return user


@router.post("/login")
def login(spec: LoginRequest, request: Request):
    user = authenticate(
        spec.username,
        spec.password.get_secret_value()
    )

    if user is None:
        raise unauthorized()

    request.state.actor = user["username"]

    return {
        "access_token": issue_token(user),
        "token_type": "bearer",
        "expires_in": TOKEN_MINUTES * 60,
        "username": user["username"],
        "role": user["role"]
    }


@router.get("/me")
def current_user(
    user: dict = Depends(get_current_user)
):
    return {
        "username": user["username"],
        "role": user["role"],
        "active": bool(user["active"])
    }
