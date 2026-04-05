from datetime import datetime

from fastapi import APIRouter, Depends, Form, HTTPException, Request, status
from fastapi.templating import Jinja2Templates
from jose import JWTError, jwt
from sqlalchemy.orm import Session
from starlette.responses import HTMLResponse, RedirectResponse, Response

from app.core.config import settings
from app.database.session import get_db
from app.models.transaction import TransactionType
from app.models.user import User, UserRole
from app.services import analytics_service
from app.services.auth_service import authenticate_user, issue_access_token, register_user
from app.services.transaction_service import create_transaction, list_transactions
from app.services.user_service import get_user_by_id

router = APIRouter(prefix="/ui", include_in_schema=False)
templates = Jinja2Templates(directory="app/templates")


def _redirect(url: str) -> RedirectResponse:
    return RedirectResponse(url=url, status_code=status.HTTP_303_SEE_OTHER)


def get_ui_current_user(request: Request, db: Session = Depends(get_db)) -> User | None:
    token = request.cookies.get("access_token")
    if not token:
        return None
    try:
        payload = jwt.decode(token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm])
        subject = payload.get("sub")
        if subject is None:
            return None
        user_id = int(subject)
    except (JWTError, ValueError):
        return None
    return get_user_by_id(db, user_id)


def require_ui_user(current_user: User | None = Depends(get_ui_current_user)) -> User:
    if current_user is None:
        raise HTTPException(status_code=status.HTTP_303_SEE_OTHER, headers={"Location": "/ui/login"})
    return current_user


def require_ui_admin(current_user: User = Depends(require_ui_user)) -> User:
    if current_user.role != UserRole.admin:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Forbidden")
    return current_user


@router.get("", response_class=RedirectResponse, response_model=None)
def ui_home(request: Request, current_user: User | None = Depends(get_ui_current_user)) -> Response:
    return _redirect("/ui/dashboard" if current_user else "/ui/login")


@router.get("/register", response_class=HTMLResponse, response_model=None)
def ui_register_page(request: Request) -> Response:
    return templates.TemplateResponse(request, "register.html", {"error": None})


@router.post("/register", response_model=None)
def ui_register(
    request: Request,
    name: str = Form(min_length=1, max_length=120),
    email: str = Form(min_length=3, max_length=255),
    password: str = Form(min_length=8, max_length=128),
    db: Session = Depends(get_db),
) -> Response:
    try:
        user = register_user(db, name=name, email=email, password=password)
    except ValueError as e:
        return templates.TemplateResponse(request, "register.html", {"error": str(e)})
    token = issue_access_token(user=user)
    response = _redirect("/ui/dashboard")
    response.set_cookie("access_token", token, httponly=True, samesite="lax")
    return response


@router.get("/login", response_class=HTMLResponse, response_model=None)
def ui_login_page(request: Request) -> Response:
    return templates.TemplateResponse(request, "login.html", {"error": None})


@router.post("/login", response_model=None)
def ui_login(
    request: Request,
    email: str = Form(min_length=3, max_length=255),
    password: str = Form(min_length=1, max_length=128),
    db: Session = Depends(get_db),
) -> Response:
    user = authenticate_user(db, email=email, password=password)
    if user is None:
        return templates.TemplateResponse(request, "login.html", {"error": "Invalid email or password"})
    token = issue_access_token(user=user)
    response = _redirect("/ui/dashboard")
    response.set_cookie("access_token", token, httponly=True, samesite="lax")
    return response


@router.post("/logout", response_model=None)
def ui_logout() -> Response:
    response = _redirect("/ui/login")
    response.delete_cookie("access_token")
    return response


@router.get("/dashboard", response_class=HTMLResponse, response_model=None)
def ui_dashboard(
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_ui_user),
) -> Response:
    effective_user_id = None if current_user.role == UserRole.admin else current_user.id
    summary = analytics_service.summary(db, user_id=effective_user_id, start_date=None, end_date=None)
    recent = analytics_service.recent_transactions(db, user_id=effective_user_id, limit=5)
    return templates.TemplateResponse(
        request,
        "dashboard.html",
        {"user": current_user, "summary": summary, "recent": recent},
    )


@router.get("/transactions", response_class=HTMLResponse, response_model=None)
def ui_transactions(
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_ui_user),
    type: str | None = None,
    category: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
    search: str | None = None,
) -> Response:
    tx_type = TransactionType(type) if type in (TransactionType.income.value, TransactionType.expense.value) else None

    parsed_start = None
    parsed_end = None
    try:
        if start_date:
            parsed_start = datetime.fromisoformat(start_date)
        if end_date:
            parsed_end = datetime.fromisoformat(end_date)
    except ValueError:
        parsed_start = None
        parsed_end = None

    if current_user.role == UserRole.viewer:
        tx_type = None
        category = None
        parsed_start = None
        parsed_end = None
        search = None

    effective_user_id = None if current_user.role == UserRole.admin else current_user.id
    items = list_transactions(
        db,
        user_id=effective_user_id,
        type=tx_type,
        category=category,
        start_date=parsed_start,
        end_date=parsed_end,
        search=search,
        limit=200,
        offset=0,
    )

    return templates.TemplateResponse(
        request,
        "transactions.html",
        {
            "user": current_user,
            "items": items,
            "filters": {
                "type": type or "",
                "category": category or "",
                "start_date": start_date or "",
                "end_date": end_date or "",
                "search": search or "",
            },
        },
    )


@router.post("/transactions", response_model=None)
def ui_create_transaction(
    amount: float = Form(gt=0),
    type: TransactionType = Form(),
    category: str = Form(min_length=1, max_length=80),
    date: str = Form(),
    notes: str | None = Form(default=None),
    user_id: int | None = Form(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_ui_admin),
) -> Response:
    raw = date.strip()
    if raw.endswith("Z"):
        raw = raw[:-1] + "+00:00"
    if "T" not in raw and " " not in raw and len(raw) == 10:
        raw = raw + "T00:00:00"
    try:
        parsed_date = datetime.fromisoformat(raw)
    except ValueError:
        return _redirect("/ui/transactions")

    target_user_id = user_id if user_id is not None else current_user.id
    create_transaction(
        db,
        user_id=target_user_id,
        amount=amount,
        type=type,
        category=category,
        date=parsed_date,
        notes=notes,
    )
    return _redirect("/ui/transactions")
