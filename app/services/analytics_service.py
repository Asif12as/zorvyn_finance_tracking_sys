from datetime import datetime

from sqlalchemy import Select, and_, case, func, select
from sqlalchemy.orm import Session

from app.models.transaction import Transaction, TransactionType


def _base_stmt(*, user_id: int | None) -> Select:
    stmt = select(Transaction)
    if user_id is not None:
        stmt = stmt.where(Transaction.user_id == user_id)
    return stmt


def summary(
    db: Session,
    *,
    user_id: int | None,
    start_date: datetime | None,
    end_date: datetime | None,
) -> dict[str, float]:
    stmt = select(
        func.coalesce(
            func.sum(case((Transaction.type == TransactionType.income, Transaction.amount), else_=0.0)),
            0.0,
        ).label("total_income"),
        func.coalesce(
            func.sum(
                case((Transaction.type == TransactionType.expense, Transaction.amount), else_=0.0)
            ),
            0.0,
        ).label("total_expense"),
    )

    conditions = []
    if user_id is not None:
        conditions.append(Transaction.user_id == user_id)
    if start_date is not None:
        conditions.append(Transaction.date >= start_date)
    if end_date is not None:
        conditions.append(Transaction.date <= end_date)
    if conditions:
        stmt = stmt.where(and_(*conditions))

    row = db.execute(stmt).one()
    total_income = float(row.total_income)
    total_expense = float(row.total_expense)
    return {"total_income": total_income, "total_expense": total_expense, "balance": total_income - total_expense}


def category_breakdown(
    db: Session,
    *,
    user_id: int | None,
    type: TransactionType,
    start_date: datetime | None,
    end_date: datetime | None,
) -> list[dict[str, float | str]]:
    stmt = select(
        Transaction.category.label("category"),
        func.coalesce(func.sum(Transaction.amount), 0.0).label("total"),
    ).where(Transaction.type == type)

    conditions = []
    if user_id is not None:
        conditions.append(Transaction.user_id == user_id)
    if start_date is not None:
        conditions.append(Transaction.date >= start_date)
    if end_date is not None:
        conditions.append(Transaction.date <= end_date)
    if conditions:
        stmt = stmt.where(and_(*conditions))

    stmt = stmt.group_by(Transaction.category).order_by(func.sum(Transaction.amount).desc())
    rows = db.execute(stmt).all()
    return [{"category": r.category, "total": float(r.total)} for r in rows]


def monthly(
    db: Session,
    *,
    user_id: int | None,
    start_date: datetime | None,
    end_date: datetime | None,
) -> list[dict[str, float | str]]:
    month_expr = func.strftime("%Y-%m", Transaction.date)
    stmt = select(
        month_expr.label("month"),
        func.coalesce(
            func.sum(case((Transaction.type == TransactionType.income, Transaction.amount), else_=0.0)),
            0.0,
        ).label("total_income"),
        func.coalesce(
            func.sum(
                case((Transaction.type == TransactionType.expense, Transaction.amount), else_=0.0)
            ),
            0.0,
        ).label("total_expense"),
    )

    conditions = []
    if user_id is not None:
        conditions.append(Transaction.user_id == user_id)
    if start_date is not None:
        conditions.append(Transaction.date >= start_date)
    if end_date is not None:
        conditions.append(Transaction.date <= end_date)
    if conditions:
        stmt = stmt.where(and_(*conditions))

    stmt = stmt.group_by(month_expr).order_by(month_expr.asc())
    rows = db.execute(stmt).all()
    results = []
    for r in rows:
        income = float(r.total_income)
        expense = float(r.total_expense)
        results.append(
            {
                "month": r.month,
                "total_income": income,
                "total_expense": expense,
                "balance": income - expense,
            }
        )
    return results


def recent_transactions(db: Session, *, user_id: int | None, limit: int) -> list[Transaction]:
    stmt = select(Transaction).order_by(Transaction.date.desc(), Transaction.id.desc()).limit(limit)
    if user_id is not None:
        stmt = stmt.where(Transaction.user_id == user_id)
    return list(db.execute(stmt).scalars().all())

