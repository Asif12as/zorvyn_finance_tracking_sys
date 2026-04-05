from app.database.base import Base
from app.database.session import engine
from app.models.transaction import Transaction
from app.models.user import User


def init_db() -> None:
    _ = (User, Transaction)
    Base.metadata.create_all(bind=engine)

