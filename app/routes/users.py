from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.deps import require_roles
from app.database.session import get_db
from app.models.user import User, UserRole
from app.schemas.user import UserCreate, UserPublic
from app.services.user_service import create_user, delete_user, list_users

router = APIRouter(prefix="/users")


@router.get(
    "",
    response_model=list[UserPublic],
    tags=["Users (Admin)"],
    summary="List Users (Admin)",
    description="Requires: Admin role.",
)
def get_users(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.admin)),
) -> list[UserPublic]:
    users = list_users(db)
    return [UserPublic(id=u.id, name=u.name, email=u.email, role=u.role) for u in users]


@router.post(
    "",
    response_model=UserPublic,
    status_code=status.HTTP_201_CREATED,
    tags=["Users (Admin)"],
    summary="Create User (Admin)",
    description="Requires: Admin role.",
)
def create_new_user(
    payload: UserCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.admin)),
) -> UserPublic:
    try:
        user = create_user(
            db,
            name=payload.name,
            email=payload.email,
            password=payload.password,
            role=payload.role,
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    return UserPublic(id=user.id, name=user.name, email=user.email, role=user.role)


@router.delete(
    "/{user_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    tags=["Users (Admin)"],
    summary="Delete User (Admin)",
    description="Requires: Admin role.",
)
def remove_user(
    user_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.admin)),
) -> None:
    ok = delete_user(db, user_id)
    if not ok:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    return None
