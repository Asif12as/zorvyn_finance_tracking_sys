from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.deps import require_min_role
from app.database.session import get_db
from app.models.transaction import TransactionType
from app.models.user import User, UserRole
from app.schemas.analytics import CategoryBreakdownItem, MonthlySummaryItem, SummaryResponse
from app.schemas.transaction import TransactionPublic
from app.services import analytics_service

router = APIRouter(prefix="/analytics")


@router.get(
    "/summary",
    response_model=SummaryResponse,
    tags=["Analytics"],
    summary="Summary (Viewer+)",
    description="Requires: Viewer/Analyst/Admin. Viewers cannot use start_date/end_date filters.",
)
def get_summary(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_min_role(UserRole.viewer)),
    start_date: datetime | None = None,
    end_date: datetime | None = None,
    recent_limit: int = Query(default=5, ge=0, le=50),
) -> SummaryResponse:
    if current_user.role == UserRole.viewer and any([start_date, end_date]):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Forbidden")
    effective_user_id = None if current_user.role == UserRole.admin else current_user.id
    data = analytics_service.summary(
        db, user_id=effective_user_id, start_date=start_date, end_date=end_date
    )
    recent = None
    if recent_limit > 0:
        recent_items = analytics_service.recent_transactions(
            db, user_id=effective_user_id, limit=recent_limit
        )
        recent = [
            TransactionPublic(
                id=t.id,
                amount=t.amount,
                type=t.type,
                category=t.category,
                date=t.date,
                notes=t.notes,
                user_id=t.user_id,
            )
            for t in recent_items
        ]
    return SummaryResponse(**data, recent_transactions=recent)


@router.get(
    "/category-breakdown",
    response_model=list[CategoryBreakdownItem],
    tags=["Analytics"],
    summary="Category Breakdown (Analyst+)",
    description="Requires: Analyst/Admin.",
)
def get_category_breakdown(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_min_role(UserRole.analyst)),
    type: TransactionType = TransactionType.expense,
    start_date: datetime | None = None,
    end_date: datetime | None = None,
) -> list[CategoryBreakdownItem]:
    effective_user_id = None if current_user.role == UserRole.admin else current_user.id
    items = analytics_service.category_breakdown(
        db, user_id=effective_user_id, type=type, start_date=start_date, end_date=end_date
    )
    return [CategoryBreakdownItem(category=i["category"], total=float(i["total"])) for i in items]


@router.get(
    "/monthly",
    response_model=list[MonthlySummaryItem],
    tags=["Analytics"],
    summary="Monthly Summary (Analyst+)",
    description="Requires: Analyst/Admin.",
)
def get_monthly(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_min_role(UserRole.analyst)),
    start_date: datetime | None = None,
    end_date: datetime | None = None,
) -> list[MonthlySummaryItem]:
    effective_user_id = None if current_user.role == UserRole.admin else current_user.id
    items = analytics_service.monthly(
        db, user_id=effective_user_id, start_date=start_date, end_date=end_date
    )
    return [
        MonthlySummaryItem(
            month=i["month"],
            total_income=float(i["total_income"]),
            total_expense=float(i["total_expense"]),
            balance=float(i["balance"]),
        )
        for i in items
    ]
