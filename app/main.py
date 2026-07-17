"""FastAPI application entry point for the User Payout Management System."""

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.core.exceptions import (
    AppValidationError,
    ConflictError,
    InsufficientBalanceError,
    NotFoundError,
    WithdrawalCooldownError,
)
from app.db.database import Base, SessionLocal, engine
from app.db.seed import seed_database

# Import all models so SQLAlchemy registers their tables before create_all().
import app.models  # noqa: F401  (side-effect import — registers User, Sale, Withdrawal)

# Create all tables on startup
Base.metadata.create_all(bind=engine)


@asynccontextmanager
async def lifespan(application: FastAPI):
    """Seed the database with initial data when the application starts."""
    db = SessionLocal()
    try:
        seed_database(db)
    finally:
        db.close()
    yield


app = FastAPI(
    title="User Payout Management System",
    description=(
        "REST API for managing affiliate sales earnings through three lifecycle phases: "
        "advance payout (10% early credit), reconciliation (admin approval/rejection), "
        "and withdrawal (user-initiated balance transfer with 24-hour cooldown)."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

# ---------------------------------------------------------------------------
# Router registration
# ---------------------------------------------------------------------------

from app.api.sales import router as sales_router
from app.api.payouts import router as payouts_router
from app.api.admin import router as admin_router
from app.api.withdrawals import router as withdrawals_router
from app.api.users import router as users_router

app.include_router(sales_router)
app.include_router(payouts_router)
app.include_router(admin_router)
app.include_router(withdrawals_router)
app.include_router(users_router)

# ---------------------------------------------------------------------------
# Global exception handlers
# ---------------------------------------------------------------------------


@app.exception_handler(NotFoundError)
async def not_found_handler(request: Request, exc: NotFoundError) -> JSONResponse:
    return JSONResponse(status_code=404, content={"detail": exc.detail})


@app.exception_handler(ConflictError)
async def conflict_handler(request: Request, exc: ConflictError) -> JSONResponse:
    return JSONResponse(status_code=409, content={"detail": exc.detail})


@app.exception_handler(AppValidationError)
async def app_validation_handler(
    request: Request, exc: AppValidationError
) -> JSONResponse:
    return JSONResponse(status_code=422, content={"detail": exc.detail})


@app.exception_handler(InsufficientBalanceError)
async def insufficient_balance_handler(
    request: Request, exc: InsufficientBalanceError
) -> JSONResponse:
    return JSONResponse(status_code=400, content={"detail": exc.detail})


@app.exception_handler(WithdrawalCooldownError)
async def withdrawal_cooldown_handler(
    request: Request, exc: WithdrawalCooldownError
) -> JSONResponse:
    return JSONResponse(status_code=429, content={"detail": exc.detail})


@app.exception_handler(RequestValidationError)
async def request_validation_handler(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    """Handle Pydantic request-body validation errors with a consistent 422 response."""
    errors = exc.errors()
    detail = "; ".join(
        f"{' -> '.join(str(loc) for loc in err['loc'])}: {err['msg']}"
        for err in errors
    )
    return JSONResponse(status_code=422, content={"detail": detail})
