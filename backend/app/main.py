from datetime import date
from io import BytesIO
from typing import Literal
from fastapi import FastAPI, Depends, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse, JSONResponse
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel, Field
from sqlalchemy import select, func, text
from sqlalchemy.orm import Session
from .config import settings
from .db import get_db
from .models import *
from .auth import current_user, passwords, token, require, role_name, PERMISSIONS, DUMMY_PASSWORD_HASH
from .security_audit import add_security_event, install_audit_middleware
from .login_throttle import login_throttle
from analytics.service import summary
from analytics.enterprise import rfm, campaign_roi, cash_flow, temporal_records
from .schemas import (
    DashboardResponse,
    ModuleResponse,
    ScenarioResponse,
    CopilotResponse,
)

app = FastAPI(title="SMARTBIZ 360", version="0.1.0")
from .business import router as business_router
app.include_router(business_router)
from .predictive import router as predictive_router
app.include_router(predictive_router)
from .scenario_lab import router as scenario_router
app.include_router(scenario_router)
from .copilot import router as copilot_router
app.include_router(copilot_router)
from .reporting import router as reporting_router
app.include_router(reporting_router)
from .executive import router as executive_router
app.include_router(executive_router)
from .admin import router as admin_router
app.include_router(admin_router)
from .presence import router as presence_router
app.include_router(presence_router)
from .databricks import router as databricks_router
app.include_router(databricks_router)

from sqlalchemy.exc import OperationalError

@app.exception_handler(OperationalError)
async def database_unavailable(request, exc):
    return JSONResponse(status_code=503, content={"detail": "Database temporarily unavailable. Check PostgreSQL and retry."})
cors_origins = [origin.strip() for origin in settings.cors_origins.split(",") if origin.strip()]
if not cors_origins or "*" in cors_origins:
    raise RuntimeError("Configure explicit CORS_ORIGINS; wildcard origins are not allowed")
app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=False,  # Authentication uses Bearer tokens, not cookies.
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
    expose_headers=["X-Request-ID"],
)

import logging
logger = logging.getLogger("smartbiz")


@app.exception_handler(RequestValidationError)
async def invalid_request(request: Request, exc: RequestValidationError):
    # Pydantic's default response echoes invalid input, including password fields.
    return JSONResponse(status_code=422, content={"detail": [
        {"loc": list(error["loc"]), "msg": error["msg"], "type": error["type"]}
        for error in exc.errors()
    ]})

@app.exception_handler(Exception)
async def unexpected_error(request: Request, exc: Exception):
    logger.error(
        "Unhandled request failure; request_id=%s",
        getattr(request.state, "request_id", "unassigned"),
        exc_info=(type(exc), exc, exc.__traceback__),
    )
    return JSONResponse(
        status_code=500,
        content={"detail": "An unexpected server error occurred"},
        headers={"X-Request-ID": getattr(request.state, "request_id", "unassigned"),
                 "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"},
    )


class Login(BaseModel):
    email: str = Field(max_length=150)
    password: str = Field(min_length=1, max_length=200)


class SessionResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    email: str
    role: str
    modules: list[str]


class ScenarioInput(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    price_change: float = Field(default=0, ge=-30, le=50)
    volume_change: float = Field(default=0, ge=-50, le=100)
    cost_change: float = Field(default=0, ge=-30, le=100)


class Question(BaseModel):
    question: str = Field(min_length=3, max_length=1000)


class DocumentInput(BaseModel):
    title: str = Field(min_length=3, max_length=150)
    content: str = Field(min_length=10, max_length=10000)


def dates(start: date | None = None, end: date | None = None):
    if start and end and start > end:
        raise HTTPException(422, "Start must be before end")
    return start, end


@app.get("/api/health")
def health(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))
    return {
        "status": "ok",
        "database": db.bind.dialect.name,
        "orders": db.scalar(select(func.count(Order.id))),
    }


@app.post("/api/auth/login", response_model=SessionResponse)
def login(body: Login, request: Request, db: Session = Depends(get_db)):
    email = body.email.strip().lower()
    client_host = request.client.host if request.client else "unknown"
    throttle_key = login_throttle.key_for(email, client_host)
    login_throttle.enforce(throttle_key)
    user = db.scalar(select(User).where(User.email == email))
    # Verify a dummy hash for unknown accounts so responses are less distinguishable.
    stored_hash = user.password_hash if user is not None else DUMMY_PASSWORD_HASH
    password_valid = passwords.verify(body.password, stored_hash)
    if user is None or not password_valid or not user.active:
        login_throttle.record_failure(throttle_key)
        add_security_event(
            db,
            request,
            action="auth.login",
            module="auth",
            entity="session",
            status="failed",
            user_id=user.id if user is not None else None,
        )
        db.commit()
        raise HTTPException(status_code=401, detail="Invalid email or password")
    login_throttle.clear(throttle_key)
    role = role_name(db, user)
    request.state.actor_id = user.id
    add_security_event(db, request, "auth.login", "auth", f"user:{user.id}")
    db.add(Audit(user_id=user.id, action="Signed in"))
    db.commit()
    return SessionResponse(
        access_token=token(user), email=user.email, role=role, modules=PERMISSIONS.get(role, [])
    )


@app.post("/api/auth/logout")
def logout(
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    locked = db.scalar(select(User).where(User.id == user.id).with_for_update().execution_options(populate_existing=True))
    if locked is None or not locked.active:
        raise HTTPException(status_code=401, detail="Invalid or expired session")
    locked.token_version += 1
    request.state.actor_id = user.id
    add_security_event(db, request, "auth.logout", "auth", f"user:{user.id}")
    db.add(Audit(user_id=user.id, action="Signed out"))
    db.commit()
    return {"message": "Signed out; all sessions for this account were revoked"}


@app.get("/api/auth/me")
def me(db: Session = Depends(get_db), user: User = Depends(current_user)):
    role = role_name(db, user)
    return {"email": user.email, "role": role, "modules": PERMISSIONS.get(role, [])}


@app.get("/api/users")
def users(db: Session = Depends(get_db), user: User = Depends(current_user)):
    if role_name(db, user) != "ADMIN":
        raise HTTPException(403, "Administrator access required")
    return [
        {"id": u.id, "email": u.email, "role": role_name(db, u), "active": u.active}
        for u in db.scalars(select(User).order_by(User.id))
    ]


@app.get("/api/dashboard", response_model=DashboardResponse)
def dashboard(
    period: tuple = Depends(dates),
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    require(db, user, "copilot")  # Legacy summary exposes cross-domain financial data.
    return summary(db, *period)


def records(db, model):
    return [
        {c.name: getattr(row, c.name) for c in model.__table__.columns}
        for row in db.scalars(select(model).limit(150))
    ]


@app.get("/api/modules/{module}", response_model=ModuleResponse)
def module_data(
    module: str,
    period: tuple = Depends(dates),
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    if module not in PERMISSIONS["ADMIN"]:
        raise HTTPException(404, "Unknown module")
    require(db, user, module)
    if module in [
        "customers",
        "marketing",
        "finance",
        "digital-marketing",
        "leadership",
        "supply-chain",
    ]:
        if module == "customers":
            rows = rfm(db, *period)[:150]
        elif module == "marketing":
            rows = campaign_roi(db, *period)
        elif module == "finance":
            rows = cash_flow(db, *period)
        else:
            rows = temporal_records(
                db,
                {
                    "digital-marketing": "digital_campaign_metrics",
                    "leadership": "team_performance",
                    "supply-chain": "supplier_performance",
                }[module],
                *period,
            )
        return {
            "scope": "Selected dates · linked enterprise facts · monetary values in INR",
            "rows": rows,
        }
    if module in ["sales", "customers", "finance", "strategy"]:
        s = summary(db, *period)
        return {
            "scope": "Selected dates",
            "rows": (
                s["top_customers"]
                if module == "customers"
                else (
                    s["trend"]
                    if module == "finance"
                    else (
                        s["underperforming"]
                        if module == "strategy"
                        else s["top_products"]
                    )
                )
            ),
        }
    mapping = {
        "hr": Employee,
        "leadership": Employee,
        "marketing": Campaign,
        "digital-marketing": Campaign,
        "operations": Inventory,
        "supply-chain": Supplier,
        "compliance": Compliance,
        "knowledge": Document,
    }
    if module in mapping:
        return {
            "scope": "Current snapshot · date filter does not apply",
            "rows": records(db, mapping[module]),
        }
    return {"scope": "Dedicated workspace", "rows": []}


@app.get("/api/data/quality")
def data_quality(db: Session = Depends(get_db), user: User = Depends(current_user)):
    if role_name(db, user) != "ADMIN":
        raise HTTPException(403, "Administrator access required")
    from database.quality import validate_database

    return validate_database(db)


@app.get("/api/forecasting")
def forecasting(db: Session = Depends(get_db), user: User = Depends(current_user)):
    require(db, user, "forecasting")
    from ml.service import forecast

    return forecast(summary(db)["trend"])


@app.post("/api/simulations", response_model=ScenarioResponse)
def simulate(
    body: ScenarioInput,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    require(db, user, "simulations")
    s = summary(db)
    revenue = (
        s["revenue"] * (1 + body.price_change / 100) * (1 + body.volume_change / 100)
    )
    cost = (
        (s["revenue"] - s["gross_profit"])
        * (1 + body.cost_change / 100)
        * (1 + body.volume_change / 100)
    )
    result = {
        "baseline_profit": s["net_profit"],
        "projected_revenue": round(revenue, 2),
        "projected_profit": round(revenue - cost - s["expenses"], 2),
        "profit_change": round(revenue - cost - s["expenses"] - s["net_profit"], 2),
    }
    row = Scenario(
        user_id=user.id, name=body.name, assumptions=body.model_dump(), result=result
    )
    db.add(row)
    db.add(Audit(user_id=user.id, action="Saved scenario: " + body.name))
    db.commit()
    db.refresh(row)
    return {"id": row.id, **result}


@app.get("/api/simulations")
def scenarios(db: Session = Depends(get_db), user: User = Depends(current_user)):
    require(db, user, "simulations")
    return [
        {"id": s.id, "name": s.name, "result": s.result, "assumptions": s.assumptions}
        for s in db.scalars(select(Scenario).where(Scenario.user_id == user.id))
    ]


@app.post("/api/knowledge")
def create_document(
    body: DocumentInput,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    require(db, user, "knowledge")
    doc = Document(**body.model_dump(), owner_id=user.id)
    db.add(doc)
    db.add(Audit(user_id=user.id, action="Created knowledge document"))
    db.commit()
    db.refresh(doc)
    return {"id": doc.id, "title": doc.title}


@app.get("/api/notifications")
def notifications(db: Session = Depends(get_db), user: User = Depends(current_user)):
    return [
        {"id": n.id, "message": n.message, "read": n.read}
        for n in db.scalars(select(Notification).where(Notification.user_id == user.id))
    ]


@app.patch("/api/notifications/{notification_id}")
def read_notification(
    notification_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    n = db.get(Notification, notification_id)
    if not n or n.user_id != user.id:
        raise HTTPException(404, "Notification not found")
    n.read = True
    db.commit()
    return {"read": True}


@app.get("/api/reports/{format}")
def report(
    format: Literal["csv", "xlsx", "pdf"],
    period: tuple = Depends(dates),
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    require(db, user, "reports")
    s = summary(db, *period)
    buf = BytesIO()
    if format == "pdf":
        from reportlab.pdfgen import canvas

        c = canvas.Canvas(buf)
        c.setFont("Helvetica-Bold", 20)
        c.drawString(50, 790, "SMARTBIZ 360 | Management Report")
        c.setFont("Helvetica", 11)
        c.drawString(
            50, 765, "Nexora Retail & E-Commerce | Synthetic demonstration data"
        )
        c.drawString(
            50,
            745,
            f'Period: {period[0] or "2024-01-01"} to {period[1] or "2026-06-30"}',
        )
        for i, k in enumerate(
            [
                "revenue",
                "gross_profit",
                "net_profit",
                "profit_margin",
                "orders",
                "customers",
                "health_score",
            ]
        ):
            c.drawString(50, 710 - i * 27, f'{k.replace("_"," ").title()}: {s[k]:,.2f}')
        c.drawString(
            50, 470, "Management estimates; excludes tax. Synthetic demonstration only."
        )
        c.save()
        mime = "application/pdf"
    else:
        import pandas as pd

        f = pd.DataFrame(s["trend"], columns=["month", "revenue", "cost"])
        if format == "csv":
            buf.write(f.to_csv(index=False).encode())
            mime = "text/csv"
        else:
            f.to_excel(buf, index=False)
            mime = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    buf.seek(0)
    return StreamingResponse(
        buf,
        media_type=mime,
        headers={
            "Content-Disposition": f"attachment; filename=smartbiz-report.{format}"
        },
    )

# Installed after routes and CORS have been configured, before the app starts serving.
install_audit_middleware(app)
