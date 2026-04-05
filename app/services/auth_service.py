from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import create_access_token, verify_password
from app.models.user import User, UserRole
from app.services.user_service import create_user, get_user_by_email


def register_user(db: Session, *, name: str, email: str, password: str) -> User:
    existing = get_user_by_email(db, email)
    if existing is not None:
        raise ValueError("Email already registered")
    has_any_user = db.execute(select(User.id)).scalars().first() is not None
    role = UserRole.viewer if has_any_user else UserRole.admin
    return create_user(db, name=name, email=email, password=password, role=role)


def authenticate_user(db: Session, *, email: str, password: str) -> User | None:
    user = get_user_by_email(db, email)
    if user is None:
        return None
    if not verify_password(password, user.hashed_password):
        return None
    return user


def issue_access_token(*, user: User) -> str:
    return create_access_token(subject=str(user.id))
