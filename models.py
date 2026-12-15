"""Database models. The only account this app has is the admin created by the
first-run setup wizard."""

import hashlib
from datetime import UTC, datetime

from flask_login import UserMixin
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import func, inspect, or_, text
from werkzeug.security import check_password_hash, generate_password_hash

db = SQLAlchemy()

# Columns added after the table was first made: create_all() makes missing
# tables, never missing columns, so upgrade() adds these to an older database.
ADDED_COLUMNS = {"email": "email VARCHAR(254)"}


def utcnow() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


class User(UserMixin, db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False, index=True)
    name = db.Column(db.String(120))
    email = db.Column(db.String(254))
    password_hash = db.Column(db.String(256), nullable=False)
    is_admin = db.Column(db.Boolean, default=False, nullable=False)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)

    @classmethod
    def find(cls, login: str) -> "User | None":
        """The account signed in to with this username or email, whatever its case."""
        login = login.strip().lower()
        if not login:
            return None
        return cls.query.filter(
            or_(func.lower(cls.username) == login, func.lower(cls.email) == login)
        ).first()

    @classmethod
    def from_session(cls, key: str) -> "User | None":
        """The account a session or remember-me cookie holds, while its password
        is still the one it was signed in with."""
        uid, _, stamp = str(key).partition(".")
        user = db.session.get(cls, int(uid)) if uid.isdigit() else None
        return user if user and stamp == user.password_stamp else None

    @property
    def display_name(self) -> str:
        return self.name or self.username

    def get_id(self) -> str:
        """The id and a stamp of the password: a new password changes the
        stamp, which ends every other session of the account."""
        return f"{self.id}.{self.password_stamp}"

    @property
    def password_stamp(self) -> str:
        return hashlib.sha256(self.password_hash.encode()).hexdigest()[:12]

    def set_password(self, password: str) -> None:
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        return check_password_hash(self.password_hash, password)


def upgrade() -> None:
    """Make the tables, and add the columns an older database lacks."""
    db.create_all()
    have = {column["name"] for column in inspect(db.engine).get_columns(User.__tablename__)}
    with db.engine.begin() as conn:
        for name, ddl in ADDED_COLUMNS.items():
            if name not in have:
                conn.execute(text(f"ALTER TABLE {User.__tablename__} ADD COLUMN {ddl}"))
