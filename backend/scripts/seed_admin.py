"""
Create or update a local admin user.

Usage:
    python scripts/seed_admin.py
    python scripts/seed_admin.py --username admin --password "Admin@12345"

Environment variables:
    ADMIN_USERNAME
    ADMIN_EMAIL
    ADMIN_PASSWORD
    ADMIN_FULL_NAME
"""
import argparse
import os
import sys
from pathlib import Path

from sqlalchemy.exc import SQLAlchemyError

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

if os.getenv("DEBUG", "").lower() not in {"", "0", "1", "true", "false", "yes", "no", "on", "off"}:
    os.environ.pop("DEBUG", None)

from app.core.database import Base, SessionLocal, engine
from app.core.security import get_password_hash
from app.models import *  # noqa: F401,F403 - registers all SQLAlchemy models
from app.models.user import User, UserRole


DEFAULT_USERNAME = "admin"
DEFAULT_EMAIL = "admin@ailibrary.local"
DEFAULT_PASSWORD = "Admin@12345"
DEFAULT_FULL_NAME = "System Admin"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Seed an admin account")
    parser.add_argument("--username", default=None, help="Admin username")
    parser.add_argument("--email", default=None, help="Admin email")
    parser.add_argument("--password", default=None, help="Admin password")
    parser.add_argument("--full-name", default=None, help="Admin full name")
    return parser.parse_args()


def value_from_env_or_default(args_value: str | None, env_name: str, default: str) -> str:
    import os

    return args_value or os.getenv(env_name) or default


def seed_admin() -> int:
    args = parse_args()
    username = value_from_env_or_default(args.username, "ADMIN_USERNAME", DEFAULT_USERNAME)
    email = value_from_env_or_default(args.email, "ADMIN_EMAIL", DEFAULT_EMAIL)
    password = value_from_env_or_default(args.password, "ADMIN_PASSWORD", DEFAULT_PASSWORD)
    full_name = value_from_env_or_default(args.full_name, "ADMIN_FULL_NAME", DEFAULT_FULL_NAME)

    if len(password) < 8:
        print("Admin password must be at least 8 characters.", file=sys.stderr)
        return 1

    Base.metadata.create_all(bind=engine)

    db = SessionLocal()
    try:
        user = db.query(User).filter(User.username == username).first()
        if not user:
            user = db.query(User).filter(User.email == email).first()

        if user:
            user.username = username
            user.email = email
            user.full_name = full_name
            user.hashed_password = get_password_hash(password)
            user.role = UserRole.ADMIN
            user.is_active = True
            action = "Updated"
        else:
            user = User(
                username=username,
                email=email,
                full_name=full_name,
                hashed_password=get_password_hash(password),
                role=UserRole.ADMIN,
                is_active=True,
            )
            db.add(user)
            action = "Created"

        db.commit()
        db.refresh(user)
        print(f"{action} admin user:")
        print(f"  username: {user.username}")
        print(f"  email: {user.email}")
        print(f"  password: {password}")
        return 0
    except SQLAlchemyError as exc:
        db.rollback()
        print(f"Failed to seed admin user: {exc}", file=sys.stderr)
        return 1
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(seed_admin())
