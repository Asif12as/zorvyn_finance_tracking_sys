from datetime import datetime

from pydantic import BaseModel, Field

from app.models.transaction import TransactionType


class TransactionCreate(BaseModel):
    amount: float = Field(gt=0)
    type: TransactionType
    category: str = Field(min_length=1, max_length=80)
    date: datetime
    notes: str | None = None
    user_id: int | None = None


class TransactionUpdate(BaseModel):
    amount: float | None = Field(default=None, gt=0)
    type: TransactionType | None = None
    category: str | None = Field(default=None, min_length=1, max_length=80)
    date: datetime | None = None
    notes: str | None = None


class TransactionPublic(BaseModel):
    id: int
    amount: float
    type: TransactionType
    category: str
    date: datetime
    notes: str | None
    user_id: int


class TransactionListResponse(BaseModel):
    total: int
    limit: int
    offset: int
    items: list[TransactionPublic]
