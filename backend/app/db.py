from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, sessionmaker
from fastapi import Request
from .config import settings


class Base(DeclarativeBase):
    pass


engine = create_engine(
    settings.database_url,
    connect_args=(
        {"check_same_thread": False}
        if settings.database_url.startswith("sqlite")
        else {"connect_timeout": 5}
    ),
    pool_pre_ping=True,
)
if settings.database_url.startswith("sqlite"):

    @event.listens_for(engine, "connect")
    def enable_fk(connection, _):
        connection.execute("PRAGMA foreign_keys=ON")


SessionLocal = sessionmaker(bind=engine)


@event.listens_for(SessionLocal, "before_commit")
def audit_transaction(session):
    # Every HTTP write commits its audit event atomically with the business data.
    # Offline seeds and ML jobs do not carry an HTTP request.
    from .security_audit import audit_before_commit
    audit_before_commit(session)


@event.listens_for(SessionLocal, "after_commit")
def mark_audited(session):
    request = session.info.get("request")
    if request is not None and session.info.pop("security_event_added", False):
        request.state.audit_committed = True


def get_db(request: Request):
    with SessionLocal() as session:
        session.info["request"] = request
        yield session
