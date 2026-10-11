"""Non-destructive first launch: migrate, seed/validate, load or train missing models."""
from pathlib import Path
from alembic import command
from alembic.config import Config
from database.seed import seed
from backend.app.db import SessionLocal
from ml.pipeline import ARTIFACTS, load_bundle, train_all


def prepare():
    command.upgrade(Config("backend/alembic.ini"), "head")
    report = seed()
    if (Path(ARTIFACTS) / "latest.json").exists():
        load_bundle()  # Invalid existing artifacts fail visibly; never silently replace them.
        model_status = "existing artifacts verified"
    else:
        with SessionLocal() as db:
            train_all(db)
        model_status = "models trained from database"
    print("Demo dataset validated; " + model_status)
    return report


if __name__ == "__main__":
    prepare()
