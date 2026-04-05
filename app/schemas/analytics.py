from pydantic import BaseModel

from app.schemas.transaction import TransactionPublic


class SummaryResponse(BaseModel):
    total_income: float
    total_expense: float
    balance: float
    recent_transactions: list[TransactionPublic] | None = None


class CategoryBreakdownItem(BaseModel):
    category: str
    total: float


class MonthlySummaryItem(BaseModel):
    month: str
    total_income: float
    total_expense: float
    balance: float
