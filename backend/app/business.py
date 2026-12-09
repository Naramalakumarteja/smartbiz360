"""Role-protected business dashboards, workflows and filtered exports."""

from datetime import date
from io import BytesIO
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field, ConfigDict
from sqlalchemy import select, insert, update
from sqlalchemy.orm import Session
from .db import Base, get_db
from .models import User, Document, Compliance, Audit
from .auth import current_user, require, role_name
from .security_audit import add_security_event
from analytics.modules import MODULES, build_module

router = APIRouter(prefix="/api/business", tags=["Business modules"])


class ModuleDashboard(BaseModel):
    module: str
    period: dict
    kpis: list[dict]
    charts: list[dict]
    tables: list[dict]
    notes: list[str]
    filters: dict


def filters(
    start: date | None = None,
    end: date | None = None,
    branch: int | None = Query(None, ge=1),
    department: int | None = Query(None, ge=1),
    category: int | None = Query(None, ge=1),
    channel: Literal["Online", "Retail", "Marketplace"] | None = None,
):
    if start and end and start > end:
        raise HTTPException(422, "Start must not follow end")
    return dict(
        start=start,
        end=end,
        branch=branch,
        department=department,
        category=category,
        channel=channel,
    )


def check_module(db, user, module):
    if module not in MODULES:
        raise HTTPException(404, "Unknown business module")
    require(db, user, module)


def safe_cell(value):
    return (
        "'" + value
        if isinstance(value, str) and value.startswith(("=", "+", "-", "@"))
        else value
    )


@router.get("/{module}/dashboard", response_model=ModuleDashboard)
def dashboard(
    module: str,
    params: dict = Depends(filters),
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    check_module(db, user, module)
    return build_module(db, module, **params)


@router.get("/{module}/owners")
def owners(
    module: str, db: Session = Depends(get_db), user: User = Depends(current_user)
):
    check_module(db, user, module)
    return [
        {"id": u.id, "label": u.email}
        for u in db.scalars(select(User).order_by(User.id))
    ]


@router.get("/{module}/export/{format}")
def export(
    module: str,
    format: Literal["csv", "xlsx", "pdf"],
    dataset: int = Query(0, ge=0),
    params: dict = Depends(filters),
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    check_module(db, user, module)
    import pandas as pd

    result = build_module(db, module, **params)
    tables = result["tables"]
    if dataset >= len(tables):
        raise HTTPException(422, "Invalid dataset index")
    buf = BytesIO()
    if format == "csv":
        frame = pd.DataFrame(tables[dataset]["rows"]).map(safe_cell)
        buf.write(frame.to_csv(index=False).encode("utf-8-sig"))
        mime = "text/csv"
    elif format == "xlsx":
        with pd.ExcelWriter(buf, engine="openpyxl") as writer:
            pd.DataFrame(result["kpis"]).to_excel(
                writer, sheet_name="KPIs", index=False
            )
            for i, t in enumerate(tables):
                pd.DataFrame(t["rows"]).map(safe_cell).to_excel(
                    writer, sheet_name=f'{i+1} {t["title"]}'[:31], index=False
                )
        mime = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    else:
        from reportlab.platypus import (
            SimpleDocTemplate,
            Paragraph,
            Spacer,
            Table,
            TableStyle,
        )
        from reportlab.lib.styles import getSampleStyleSheet
        from reportlab.lib import colors
        from xml.sax.saxutils import escape

        styles = getSampleStyleSheet()
        story = [
            Paragraph(
                "SMARTBIZ 360 / " + module.replace("-", " ").title(), styles["Title"]
            ),
            Paragraph(
                f"Selected period: {result['period']['start']} to {result['period']['end']}. All monetary values INR. Synthetic business data.",
                styles["Normal"],
            ),
            Spacer(1, 18),
        ]
        values = [["Metric", "Value"]] + [
            [
                k["label"],
                (
                    "Not available"
                    if k["value"] is None
                    else (
                        f"{k['value']:,.2f}"
                        if isinstance(k["value"], (int, float))
                        else str(k["value"])
                    )
                ),
            ]
            for k in result["kpis"]
        ]
        t = Table(values, colWidths=[300, 180])
        t.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#dcece2")),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
                ]
            )
        )
        story.append(t)
        story.append(Spacer(1, 18))
        for note in result["notes"]:
            story.extend([Paragraph(escape(note), styles["Normal"]), Spacer(1, 10)])
        story.append(
            Paragraph(
                "Executive summary export. Use Excel for all datasets or CSV for the selected table.",
                styles["Normal"],
            )
        )
        SimpleDocTemplate(buf).build(story)
        mime = "application/pdf"
    buf.seek(0)
    return StreamingResponse(
        buf,
        media_type=mime,
        headers={
            "Content-Disposition": f"attachment; filename=smartbiz-{module}.{format}"
        },
    )


class StrictBody(BaseModel):
    model_config = ConfigDict(extra="forbid")


class StrategyBody(StrictBody):
    kind: Literal[
        "Strength", "Weakness", "Opportunity", "Threat", "Objective", "Initiative"
    ]
    title: str = Field(min_length=3, max_length=200)
    description: str = Field(min_length=3, max_length=5000)
    owner_id: int = Field(ge=1)
    perspective: Literal["Financial", "Customer", "Internal", "Learning"]
    target: float = Field(ge=0, le=1e12, allow_inf_nan=False)
    progress: float = Field(ge=0, le=100, allow_inf_nan=False)
    status: Literal["Planned", "In progress", "Complete", "On hold"]
    due_date: date


class KnowledgeBody(StrictBody):
    title: str = Field(min_length=3, max_length=150)
    content: str = Field(min_length=10, max_length=10000)
    category: str = Field(min_length=1, max_length=80)
    document_type: Literal["Document", "FAQ", "Best practice"]
    tags: str = Field(default="", max_length=300)
    updated_on: date


class ComplianceBody(StrictBody):
    title: str = Field(min_length=3, max_length=150)
    due_date: date
    status: Literal["Open", "In progress", "Complete"]
    owner_id: int = Field(ge=1)
    risk: Literal["Low", "Medium", "High", "Critical"]
    notes: str = Field(default="", max_length=2000)
    reminder_days: int = Field(default=30, ge=0, le=180)


class AssumptionBody(StrictBody):
    value: float = Field(gt=0, le=1e12, allow_inf_nan=False)


def validate_owner(db, id):
    if not db.get(User, id):
        raise HTTPException(422, "Owner must be an existing user")


def audit(db, user, action, entity):
    db.add(Audit(user_id=user.id, action=action))
    add_security_event(db, db.info["request"], action, action.split(".")[0], entity)
    db.commit()


@router.post("/strategy/records")
def create_strategy(
    body: StrategyBody,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    require(db, user, "strategy")
    validate_owner(db, body.owner_id)
    t = Base.metadata.tables["strategic_records"]
    id = db.execute(
        t.insert().values(**body.model_dump()).returning(t.c.id)
    ).scalar_one()
    audit(db, user, "strategy.create", f"strategic_records:{id}")
    return {"id": id}


@router.put("/strategy/records/{id}")
def edit_strategy(
    id: int,
    body: StrategyBody,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    require(db, user, "strategy")
    validate_owner(db, body.owner_id)
    t = Base.metadata.tables["strategic_records"]
    if not db.execute(select(t.c.id).where(t.c.id == id)).first():
        raise HTTPException(404, "Strategic record not found")
    db.execute(t.update().where(t.c.id == id).values(**body.model_dump()))
    audit(db, user, "strategy.update", f"strategic_records:{id}")
    return {"id": id}


@router.put("/strategy/assumptions/{id}")
def edit_assumption(
    id: int,
    body: AssumptionBody,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    if role_name(db, user) not in ["ADMIN", "EXECUTIVE"]:
        raise HTTPException(403, "Executive or administrator role required")
    t = Base.metadata.tables["business_assumptions"]
    if not db.execute(select(t.c.id).where(t.c.id == id)).first():
        raise HTTPException(404, "Assumption not found")
    db.execute(t.update().where(t.c.id == id).values(value=body.value))
    audit(db, user, "strategy.update", f"business_assumptions:{id}")
    return {"id": id}


def write_document(body, db, user, id=None):
    require(db, user, "knowledge")
    doc = db.get(Document, id) if id else Document(owner_id=user.id)
    if doc is None:
        raise HTTPException(404, "Document not found")
    doc.title = body.title
    doc.content = body.content
    db.add(doc)
    db.flush()
    meta = Base.metadata.tables["document_metadata"]
    existing = db.execute(
        select(meta.c.id).where(meta.c.document_id == doc.id)
    ).scalar()
    values = body.model_dump(exclude={"title", "content"})
    if existing:
        db.execute(meta.update().where(meta.c.id == existing).values(**values))
    else:
        db.execute(meta.insert().values(document_id=doc.id, **values))
    audit(db, user, "knowledge.update" if id else "knowledge.create", f"documents:{doc.id}")
    return {"id": doc.id}


@router.post("/knowledge/records")
def create_document(
    body: KnowledgeBody,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    return write_document(body, db, user)


@router.put("/knowledge/records/{id}")
def edit_document(
    id: int,
    body: KnowledgeBody,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    return write_document(body, db, user, id)


def write_compliance(body, db, user, id=None):
    require(db, user, "compliance")
    validate_owner(db, body.owner_id)
    record = db.get(Compliance, id) if id else Compliance()
    if record is None:
        raise HTTPException(404, "Control not found")
    record.title = body.title
    record.due_date = body.due_date
    record.status = body.status
    db.add(record)
    db.flush()
    t = Base.metadata.tables["compliance_tracking"]
    existing = db.execute(select(t.c.id).where(t.c.record_id == record.id)).scalar()
    values = body.model_dump(exclude={"title", "due_date", "status"})
    if existing:
        db.execute(t.update().where(t.c.id == existing).values(**values))
    else:
        db.execute(t.insert().values(record_id=record.id, **values))
    audit(db, user, "compliance.update" if id else "compliance.create", f"compliance:{record.id}")
    return {"id": record.id}


@router.post("/compliance/records")
def create_control(
    body: ComplianceBody,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    return write_compliance(body, db, user)


@router.put("/compliance/records/{id}")
def edit_control(
    id: int,
    body: ComplianceBody,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    return write_compliance(body, db, user, id)
