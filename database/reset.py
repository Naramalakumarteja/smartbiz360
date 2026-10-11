"""Back up and replace synthetic records without dropping schema/migrations.

Usage: python -m database.reset --confirm-synthetic-reset --seed 360
Stop the API before resetting. SQLite uses its online backup API;
PostgreSQL requires pg_dump and produces a restorable custom-format dump.
"""

import argparse
from datetime import datetime, timezone
from pathlib import Path
import os
import shutil
import sqlite3
import subprocess
from sqlalchemy import delete
from backend.app.db import Base, engine
from backend.app import models
from database.seed import seed


def backup_database(directory):
    directory = Path(directory).resolve()
    directory.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    if engine.dialect.name == "sqlite":
        source = Path(engine.url.database).resolve()
        if not source.is_file():
            raise RuntimeError("Database does not exist: " + str(source))
        target = directory / f"smartbiz-before-reset-{stamp}.sqlite"
        with sqlite3.connect(source) as src, sqlite3.connect(target) as dst:
            src.backup(dst)
    elif engine.dialect.name == "postgresql":
        executable = shutil.which("pg_dump")
        if not executable:
            raise RuntimeError(
                "pg_dump is required for a backup before PostgreSQL reset"
            )
        target = directory / f"smartbiz-before-reset-{stamp}.dump"
        url = engine.url
        env = os.environ.copy()
        env.update(
            PGHOST=url.host or "localhost",
            PGPORT=str(url.port or 5432),
            PGDATABASE=url.database or "",
            PGUSER=url.username or "",
            PGPASSWORD=url.password or "",
        )
        subprocess.run(
            [executable, "--format=custom", "--file", str(target)], env=env, check=True
        )
    else:
        raise RuntimeError("Only SQLite and PostgreSQL reset are supported")
    return target


def reset(seed_value=360, backup_dir="data/backups"):
    backup = backup_database(backup_dir)
    try:
        with engine.begin() as connection:
            for table in reversed(Base.metadata.sorted_tables):
                connection.execute(delete(table))
            report = seed(seed_value, connection=connection)
        return backup, report
    except Exception as exc:
        raise RuntimeError(
            f"Regeneration rolled back. Additional backup available at {backup}."
        ) from exc


if __name__ == "__main__":
    import json

    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--confirm-synthetic-reset", action="store_true")
    p.add_argument("--seed", type=int, default=360)
    p.add_argument("--backup-dir", default="data/backups")
    args = p.parse_args()
    if not args.confirm_synthetic_reset:
        p.error(
            "Explicit --confirm-synthetic-reset is required; this replaces all application records."
        )
    print("Target:", engine.url.render_as_string(hide_password=True))
    backup, report = reset(args.seed, args.backup_dir)
    print("Backup:", backup)
    print(json.dumps(report, indent=2, default=str))
