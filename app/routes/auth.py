from fastapi import APIRouter, Depends, Form, HTTPException, status
from pydantic import EmailStr
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.schemas.auth import LoginRequest, RegisterRequest, TokenResponse
from app.schemas.user import UserPublic
from app.services.auth_service import authenticate_user, issue_access_token, register_user

router = APIRouter(prefix="/auth")


@router.post(
    "/register",
    response_model=UserPublic,
    status_code=status.HTTP_201_CREATED,
    tags=["Auth (JSON)"],
    summary="Register (JSON)",
    description="Public endpoint. API-friendly JSON endpoint. Use /auth/register-form if you want a form UI in Swagger.",
)
def register(payload: RegisterRequest, db: Session = Depends(get_db)) -> UserPublic:
    try:
        user = register_user(db, name=payload.name, email=payload.email, password=payload.password)
        return UserPublic(id=user.id, name=user.name, email=user.email, role=user.role)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.post(
    "/register-form",
    response_model=UserPublic,
    status_code=status.HTTP_201_CREATED,
    tags=["Auth (Form UI)"],
    summary="Register (Form)",
    description="Public endpoint. Swagger-friendly form endpoint (application/x-www-form-urlencoded). Same behavior as /auth/register.",
)
def register_form(
    name: str = Form(min_length=1, max_length=120),
    email: EmailStr = Form(),
    password: str = Form(min_length=8, max_length=128),
    db: Session = Depends(get_db),
) -> UserPublic:
    try:
        user = register_user(db, name=name, email=str(email), password=password)
        return UserPublic(id=user.id, name=user.name, email=user.email, role=user.role)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.post(
    "/login",
    response_model=TokenResponse,
    tags=["Auth (JSON)"],
    summary="Login (JSON)",
    description="Public endpoint. API-friendly JSON endpoint. Use /auth/login-form if you want a form UI in Swagger.",
)
def login(payload: LoginRequest, db: Session = Depends(get_db)) -> TokenResponse:
    user = authenticate_user(db, email=payload.email, password=payload.password)
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")
    token = issue_access_token(user=user)
    return TokenResponse(access_token=token)


@router.post(
    "/login-form",
    response_model=TokenResponse,
    tags=["Auth (Form UI)"],
    summary="Login (Form)",
    description="Public endpoint. Swagger-friendly form endpoint (application/x-www-form-urlencoded). Same behavior as /auth/login.",
)
def login_form(
    email: EmailStr = Form(),
    password: str = Form(min_length=1, max_length=128),
    db: Session = Depends(get_db),
) -> TokenResponse:
    user = authenticate_user(db, email=str(email), password=password)
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")
    token = issue_access_token(user=user)
    return TokenResponse(access_token=token)
