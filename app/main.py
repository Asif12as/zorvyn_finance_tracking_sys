from fastapi import FastAPI

from app.core.config import settings
from app.database.init_db import init_db
from app.routes.analytics import router as analytics_router
from app.routes.auth import router as auth_router
from app.routes.transactions import router as transactions_router
from app.routes.ui import router as ui_router
from app.routes.users import router as users_router


def create_app() -> FastAPI:
    openapi_tags = [
        {
            "name": "Auth (JSON)",
            "description": "JSON request bodies for API consumers (Postman, frontend apps).",
        },
        {
            "name": "Auth (Form UI)",
            "description": "Form-encoded variants added to make Swagger testing easier. Same business logic as the JSON endpoints.",
        },
        {
            "name": "Transactions",
            "description": "Transactions CRUD and listing/filtering.",
        },
        {
            "name": "Transactions (JSON)",
            "description": "JSON request bodies for API consumers.",
        },
        {
            "name": "Transactions (Form UI)",
            "description": "Form-encoded variant added for Swagger UI testing. Same behavior as the JSON create endpoint.",
        },
        {
            "name": "Analytics",
            "description": "Summary and reporting endpoints (Viewer+ / Analyst+ as indicated per endpoint).",
        },
        {
            "name": "Users (Admin)",
            "description": "Admin-only user management.",
        },
    ]

    app = FastAPI(title=settings.app_name, openapi_tags=openapi_tags)

    @app.on_event("startup")
    def _startup() -> None:
        init_db()

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    app.include_router(auth_router)
    app.include_router(transactions_router)
    app.include_router(analytics_router)
    app.include_router(users_router)
    app.include_router(ui_router)

    return app


app = create_app()
