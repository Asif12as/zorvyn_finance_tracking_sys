from datetime import datetime

from sqlalchemy import Select, and_, func, or_, select
from sqlalchemy.orm import Session

from app.models.transaction import Transaction, TransactionType


def _apply_transaction_filters(
    stmt: Select,
    *,
    user_id: int | None,
    type: TransactionType | None,
    category: str | None,
    start_date: datetime | None,
    end_date: datetime | None,
    search: str | None,
) -> Select:
    conditions = []
    if user_id is not None:
        conditions.append(Transaction.user_id == user_id)
    if type is not None:
        conditions.append(Transaction.type == type)
    if category is not None:
        conditions.append(Transaction.category == category)
    if start_date is not None:
        conditions.append(Transaction.date >= start_date)
    if end_date is not None:
        conditions.append(Transaction.date <= end_date)
    if search is not None and search.strip():
        term = f"%{search.strip()}%"
        conditions.append(or_(Transaction.category.ilike(term), Transaction.notes.ilike(term)))
    if conditions:
        stmt = stmt.where(and_(*conditions))
    return stmt


def create_transaction(
    db: Session,
    *,
    user_id: int,
    amount: float,
    type: TransactionType,
    category: str,
    date: datetime,
    notes: str | None,
) -> Transaction:
    tx = Transaction(
        user_id=user_id, amount=amount, type=type, category=category, date=date, notes=notes
    )
    db.add(tx)
    db.commit()
    db.refresh(tx)
    return tx


def get_transaction(db: Session, tx_id: int) -> Transaction | None:
    return db.get(Transaction, tx_id)


def list_transactions(
    db: Session,
    *,
    user_id: int | None,
    type: TransactionType | None,
    category: str | None,
    start_date: datetime | None,
    end_date: datetime | None,
    search: str | None,
    limit: int,
    offset: int,
) -> list[Transaction]:
    stmt = select(Transaction).order_by(Transaction.date.desc(), Transaction.id.desc())
    stmt = _apply_transaction_filters(
        stmt,
        user_id=user_id,
        type=type,
        category=category,
        start_date=start_date,
        end_date=end_date,
        search=search,
    )
    stmt = stmt.limit(limit).offset(offset)
    return list(db.execute(stmt).scalars().all())


def count_transactions(
    db: Session,
    *,
    user_id: int | None,
    type: TransactionType | None,
    category: str | None,
    start_date: datetime | None,
    end_date: datetime | None,
    search: str | None,
) -> int:
    stmt = select(func.count(Transaction.id))
    stmt = _apply_transaction_filters(
        stmt,
        user_id=user_id,
        type=type,
        category=category,
        start_date=start_date,
        end_date=end_date,
        search=search,
    )
    return int(db.execute(stmt).scalar_one())


def update_transaction(db: Session, tx: Transaction) -> Transaction:
    db.add(tx)
    db.commit()
    db.refresh(tx)
    return tx


def delete_transaction(db: Session, tx: Transaction) -> None:
    db.delete(tx)
    db.commit()

