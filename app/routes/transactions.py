from datetime import datetime

from fastapi import APIRouter, Depends, Form, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.deps import require_min_role, require_roles
from app.database.session import get_db
from app.models.transaction import TransactionType
from app.models.user import User, UserRole
from app.schemas.transaction import (
    TransactionCreate,
    TransactionListResponse,
    TransactionPublic,
    TransactionUpdate,
)
from app.services.transaction_service import (
    count_transactions,
    create_transaction,
    delete_transaction,
    get_transaction,
    list_transactions,
    update_transaction,
)

router = APIRouter(prefix="/transactions")


@router.post(
    "",
    response_model=TransactionPublic,
    status_code=status.HTTP_201_CREATED,
    tags=["Transactions (JSON)"],
    summary="Create Transaction (JSON)",
    description="Requires: Admin role. API-friendly JSON endpoint. Use /transactions/form if you want a form UI in Swagger.",
)
def create_tx(
    payload: TransactionCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.admin)),
) -> TransactionPublic:
    target_user_id = payload.user_id if payload.user_id is not None else current_user.id
    tx = create_transaction(
        db,
        user_id=target_user_id,
        amount=payload.amount,
        type=payload.type,
        category=payload.category,
        date=payload.date,
        notes=payload.notes,
    )
    return TransactionPublic(
        id=tx.id,
        amount=tx.amount,
        type=tx.type,
        category=tx.category,
        date=tx.date,
        notes=tx.notes,
        user_id=tx.user_id,
    )


@router.post(
    "/form",
    response_model=TransactionPublic,
    status_code=status.HTTP_201_CREATED,
    tags=["Transactions (Form UI)"],
    summary="Create Transaction (Form)",
    description="Requires: Admin role. Swagger-friendly form endpoint (application/x-www-form-urlencoded). Same behavior as POST /transactions.",
)
def create_tx_form(
    amount: float = Form(gt=0),
    type: TransactionType = Form(),
    category: str = Form(min_length=1, max_length=80),
    date: str = Form(),
    notes: str | None = Form(default=None),
    user_id: int | None = Form(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.admin)),
) -> TransactionPublic:
    raw = date.strip()
    if raw.endswith("Z"):
        raw = raw[:-1] + "+00:00"
    if "T" not in raw and " " not in raw and len(raw) == 10:
        raw = raw + "T00:00:00"
    try:
        parsed_date = datetime.fromisoformat(raw)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid date format. Use ISO 8601, e.g. 2026-01-10T10:00:00",
        )

    target_user_id = user_id if user_id is not None else current_user.id
    tx = create_transaction(
        db,
        user_id=target_user_id,
        amount=amount,
        type=type,
        category=category,
        date=parsed_date,
        notes=notes,
    )
    return TransactionPublic(
        id=tx.id,
        amount=tx.amount,
        type=tx.type,
        category=tx.category,
        date=tx.date,
        notes=tx.notes,
        user_id=tx.user_id,
    )


@router.get(
    "",
    response_model=TransactionListResponse,
    tags=["Transactions"],
    summary="List Transactions (Viewer+)",
    description="Requires: Viewer/Analyst/Admin. Viewers can list without filters; filtering is allowed for Analyst/Admin.",
)
def get_txs(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_min_role(UserRole.viewer)),
    type: TransactionType | None = None,
    category: str | None = None,
    start_date: datetime | None = None,
    end_date: datetime | None = None,
    search: str | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> TransactionListResponse:
    if current_user.role == UserRole.viewer:
        if any([type, category, start_date, end_date, search]):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Forbidden")

    effective_user_id = None if current_user.role == UserRole.admin else current_user.id
    items = list_transactions(
        db,
        user_id=effective_user_id,
        type=type,
        category=category,
        start_date=start_date,
        end_date=end_date,
        search=search,
        limit=limit,
        offset=offset,
    )
    total = count_transactions(
        db,
        user_id=effective_user_id,
        type=type,
        category=category,
        start_date=start_date,
        end_date=end_date,
        search=search,
    )
    return TransactionListResponse(
        total=total,
        limit=limit,
        offset=offset,
        items=[
            TransactionPublic(
                id=t.id,
                amount=t.amount,
                type=t.type,
                category=t.category,
                date=t.date,
                notes=t.notes,
                user_id=t.user_id,
            )
            for t in items
        ],
    )


@router.get(
    "/{tx_id}",
    response_model=TransactionPublic,
    tags=["Transactions"],
    summary="Get Transaction (Viewer+)",
    description="Requires: Viewer/Analyst/Admin. Non-admin users can only access their own transactions.",
)
def get_tx(
    tx_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_min_role(UserRole.viewer)),
) -> TransactionPublic:
    tx = get_transaction(db, tx_id)
    if tx is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Transaction not found")
    if current_user.role != UserRole.admin and tx.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Forbidden")
    return TransactionPublic(
        id=tx.id,
        amount=tx.amount,
        type=tx.type,
        category=tx.category,
        date=tx.date,
        notes=tx.notes,
        user_id=tx.user_id,
    )


@router.put(
    "/{tx_id}",
    response_model=TransactionPublic,
    tags=["Transactions"],
    summary="Update Transaction (Admin)",
    description="Requires: Admin role.",
)
def update_tx(
    tx_id: int,
    payload: TransactionUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.admin)),
) -> TransactionPublic:
    tx = get_transaction(db, tx_id)
    if tx is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Transaction not found")
    if payload.amount is not None:
        tx.amount = payload.amount
    if payload.type is not None:
        tx.type = payload.type
    if payload.category is not None:
        tx.category = payload.category
    if payload.date is not None:
        tx.date = payload.date
    if payload.notes is not None:
        tx.notes = payload.notes
    tx = update_transaction(db, tx)
    return TransactionPublic(
        id=tx.id,
        amount=tx.amount,
        type=tx.type,
        category=tx.category,
        date=tx.date,
        notes=tx.notes,
        user_id=tx.user_id,
    )


@router.delete(
    "/{tx_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    tags=["Transactions"],
    summary="Delete Transaction (Admin)",
    description="Requires: Admin role.",
)
def delete_tx(
    tx_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.admin)),
) -> None:
    tx = get_transaction(db, tx_id)
    if tx is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Transaction not found")
    delete_transaction(db, tx)
    return None
