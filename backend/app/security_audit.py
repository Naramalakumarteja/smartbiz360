"""Security audit events and request-level activity logging."""

import logging
from uuid import uuid4

from fastapi import Request

from .db import SessionLocal
from .models import SecurityEvent

logger = logging.getLogger("smartbiz.security")


def add_security_event(
    db,
    request: Request,
    action: str,
    module: str,
    entity: str,
    status: str = "success",
    user_id: int | None = None,
) -> None:
    """Add an event to the caller's transaction; caller decides when to commit."""
    actor_id = user_id if user_id is not None else getattr(request.state, "actor_id", None)
    db.add(
        SecurityEvent(
            user_id=actor_id,
            action=action[:100],
            module=module[:50],
            entity=str(entity)[:250],
            status=status[:30],
            request_id=getattr(request.state, "request_id", str(uuid4())),
        )
    )
    db.info["security_event_added"] = True


def request_event(request):
    route = request.scope.get("route")
    path = getattr(route, "path", request.url.path)
    parts = path.removeprefix("/api/").split("/")
    module = parts[1] if parts[0] == "business" and len(parts) > 1 else parts[0]
    action = {"POST": "create", "PUT": "update", "PATCH": "update", "DELETE": "delete"}.get(request.method, "access")
    if "/export" in path or "/download/" in path or path.startswith("/api/reports/"):
        action = "export"
    if parts[0] in {"scenario-lab", "simulations"}:
        module = "simulations"
        if request.method == "POST":
            action = "execute" if path.endswith("preview") else "save"
    if parts[0] == "auth" and len(parts) > 1:
        action = parts[1]
    if parts[0] == "reporting":
        module = "reports"
        if request.method == "POST":
            action = "restore" if path.endswith("restore") else "generate"
    identifiers = ",".join(f"{key}={value}" for key, value in request.path_params.items())
    return f"{module}.{action}", module, path + (" " + identifiers if identifiers else "")


def audit_before_commit(db):
    request = db.info.get("request")
    if request is None or db.info.get("security_event_added") or request.method not in {"POST", "PUT", "PATCH", "DELETE"}:
        return
    action, module, entity = request_event(request)
    # Capture generated IDs without persisting document bodies, credentials or tokens.
    affected = [row for row in list(db.new) + list(db.dirty)
                if row.__class__.__name__ not in {"Audit", "SecurityEvent"}]
    db.flush()
    ids = [f"{row.__tablename__}:{row.id}" for row in affected if hasattr(row, "id")]
    if ids:
        entity = ",".join(ids)
    add_security_event(db, request, action, module, entity)


def install_audit_middleware(app) -> None:
    """Record write/export requests without persisting secrets or request bodies."""

    @app.middleware("http")
    async def audit_requests(request: Request, call_next):
        request.state.request_id = str(uuid4())
        response = None
        try:
            response = await call_next(request)
            return response
        finally:
            route = request.scope.get("route")
            route_path = getattr(route, "path", request.url.path)
            path = request.url.path
            should_log = (
                path.startswith("/api/")
                and not getattr(request.state, "audit_committed", False)
                and (
                    (response is not None and response.status_code in {401, 403})
                    or
                    request.method in {"POST", "PUT", "PATCH", "DELETE"}
                    or "/export/" in route_path
                    or route_path.endswith("/export")
                    or "/download/" in route_path
                    or route_path.startswith("/api/reports/")
                )
            )
            if should_log:
                code = response.status_code if response is not None else 500
                action, module, entity = request_event(request)
                status = (
                    "success" if code < 400 else
                    "denied" if code in {401, 403} else
                    "failed"
                )
                try:
                    with SessionLocal() as db:
                        add_security_event(
                            db,
                            request,
                            action=action,
                            module=module,
                            entity=entity,
                            status=status,
                        )
                        db.commit()
                except Exception:
                    # Logging failure must not turn a successfully committed request into a 500.
                    logger.warning(
                        "Could not persist request audit event; request_id=%s",
                        request.state.request_id,
                        exc_info=True,
                    )
            if response is not None:
                response.headers["X-Request-ID"] = request.state.request_id
                response.headers["X-Content-Type-Options"] = "nosniff"
                response.headers["Cache-Control"] = "no-store"
