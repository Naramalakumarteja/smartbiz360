"""Create local configuration once; never overwrite an existing environment."""

import secrets
from pathlib import Path

root = Path(__file__).resolve().parents[1]
(root / "data").mkdir(exist_ok=True)
env = root / ".env"
if env.exists():
    print("Existing .env preserved.")
else:
    database_password = secrets.token_urlsafe(24)
    env.write_text(
        f"DATABASE_URL=postgresql+psycopg://smartbiz:{database_password}@127.0.0.1:5432/smartbiz\n"
        f"POSTGRES_PASSWORD={database_password}\n"
        f"JWT_SECRET={secrets.token_urlsafe(48)}\n"
        f"SEED_PASSWORD={secrets.token_urlsafe(18)}\n",
        encoding="utf-8",
    )
    print("Created .env with random local credentials. Read SEED_PASSWORD to sign in.")
