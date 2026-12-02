import os
import re
import jwt
import sqlite3
import argparse
import getpass

from pathlib import Path
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone

from argon2 import PasswordHasher
from argon2.exceptions import VerificationError


STATE_DIR = Path.home() / ".local/state/minicloud"
DB_PATH = STATE_DIR / "users.db"

SECRET_PATH = (
    Path.home() / ".config/minicloud/jwt-secret"
)

ALGORITHM = "HS256"
TOKEN_MINUTES = 30
ISSUER = "minicloud-kvm"
AUDIENCE = "minicloud-api"

ROLES = {"admin", "operator", "viewer"}

hasher = PasswordHasher()


@contextmanager
def database():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row

    try:
        with conn:
            yield conn
    finally:
        conn.close()


def init_users_db():
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    STATE_DIR.chmod(0o700)

    fd = os.open(
        DB_PATH,
        os.O_CREAT | os.O_RDWR,
        0o600
    )

    os.close(fd)
    DB_PATH.chmod(0o600)

    with database() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL CHECK (
                    role IN ('admin', 'operator', 'viewer')
                ),
                active INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL
            )
        """)


def create_user(username, password, role):
    if not re.fullmatch(
        r"[a-z0-9][a-z0-9_-]{2,31}", username
    ):
        raise ValueError("Identifiant invalide")

    if not 12 <= len(password) <= 128:
        raise ValueError(
            "Mot de passe : 12 a 128 caracteres"
        )

    if role not in ROLES:
        raise ValueError("Role invalide")

    password_hash = hasher.hash(password)

    with database() as conn:
        conn.execute("""
            INSERT INTO users (
                username,
                password_hash,
                role,
                created_at
            )
            VALUES (?, ?, ?, ?)
        """, (
            username,
            password_hash,
            role,
            datetime.now(timezone.utc).isoformat()
        ))


def get_user(username):
    with database() as conn:
        row = conn.execute("""
            SELECT id, username, role, active
            FROM users
            WHERE username = ?
        """, (username,)).fetchone()

        return dict(row) if row else None


def authenticate(username, password):
    if len(password) > 128:
        return None

    with database() as conn:
        row = conn.execute("""
            SELECT *
            FROM users
            WHERE username = ?
        """, (username,)).fetchone()

    if row is None or not row["active"]:
        return None

    try:
        hasher.verify(
            row["password_hash"],
            password
        )
    except VerificationError:
        return None

    return get_user(username)


def get_secret():
    secret = SECRET_PATH.read_text().strip()

    if len(secret) < 64:
        raise RuntimeError("Cle JWT invalide")

    return secret


def issue_token(user):
    now = datetime.now(timezone.utc)

    payload = {
        "sub": user["username"],
        "iat": now,
        "exp": now + timedelta(
            minutes=TOKEN_MINUTES
        ),
        "iss": ISSUER,
        "aud": AUDIENCE
    }

    return jwt.encode(
        payload,
        get_secret(),
        algorithm=ALGORITHM
    )


def verify_token(token):
    try:
        payload = jwt.decode(
            token,
            get_secret(),
            algorithms=[ALGORITHM],
            issuer=ISSUER,
            audience=AUDIENCE,
            options={
                "require": [
                    "sub", "iat", "exp", "iss", "aud"
                ]
            }
        )
    except jwt.InvalidTokenError:
        return None

    user = get_user(payload["sub"])

    if user is None or not user["active"]:
        return None

    return user


def list_users():
    with database() as conn:
        rows = conn.execute("""
            SELECT username, role, active
            FROM users
            ORDER BY id
        """).fetchall()

    return [dict(row) for row in rows]


if __name__ == "__main__":
    init_users_db()

    parser = argparse.ArgumentParser()

    commands = parser.add_subparsers(
        dest="command",
        required=True
    )

    create = commands.add_parser("create-user")
    create.add_argument("username")
    create.add_argument("role", choices=sorted(ROLES))

    commands.add_parser("list-users")

    args = parser.parse_args()

    if args.command == "create-user":
        password = getpass.getpass("Mot de passe : ")
        confirmation = getpass.getpass(
            "Confirmation : "
        )

        if password != confirmation:
            raise SystemExit(
                "Les mots de passe sont differents"
            )

        try:
            create_user(
                args.username,
                password,
                args.role
            )
        except (ValueError, sqlite3.IntegrityError) as exc:
            raise SystemExit(f"Erreur : {exc}")

        print("Utilisateur cree avec succes.")

    elif args.command == "list-users":
        for user in list_users():
            print(user)
