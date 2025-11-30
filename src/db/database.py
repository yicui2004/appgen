"""Database connection and session management."""

from pathlib import Path
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session
from contextlib import contextmanager

from .models import Base
from ..config import get_config


# Global engine and session factory
_engine = None
_SessionFactory = None


def init_db(db_path: str = None) -> None:
    """Initialize the database and create tables."""
    global _engine, _SessionFactory

    if db_path is None:
        config = get_config()
        db_path = config.storage.database

    # Ensure directory exists
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)

    # Create engine
    _engine = create_engine(
        f"sqlite:///{db_path}",
        echo=False,
        connect_args={"check_same_thread": False},
    )

    # Create tables
    Base.metadata.create_all(_engine)

    # Create session factory
    _SessionFactory = sessionmaker(bind=_engine, expire_on_commit=False)


def get_session() -> Session:
    """Get a new database session."""
    global _SessionFactory

    if _SessionFactory is None:
        init_db()

    return _SessionFactory()


@contextmanager
def get_db():
    """Context manager for database sessions."""
    session = get_session()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


# ==================== CRUD Operations ====================

def create_user(email: str, password: str) -> "User":
    """Create a new user (fake auth - stores password as-is)."""
    import uuid
    from .models import User

    with get_db() as db:
        user = User(
            id=str(uuid.uuid4()),
            email=email,
            password_hash=password,  # Fake auth, no hashing
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        return user


def get_user_by_email(email: str) -> "User":
    """Get user by email."""
    from .models import User

    with get_db() as db:
        return db.query(User).filter(User.email == email).first()


def get_user_by_id(user_id: str) -> "User":
    """Get user by ID."""
    from .models import User

    with get_db() as db:
        return db.query(User).filter(User.id == user_id).first()


def create_generation(
    user_id: str,
    prompt: str,
    code: str = None,
    score: float = None,
    passed: bool = False,
    iterations: int = 1,
    journeys: dict = None,
    tests: dict = None,
    static_analysis: dict = None,
    runtime_result: dict = None,
    judge_result: dict = None,
) -> "Generation":
    """Create a new generation record."""
    import uuid
    from .models import Generation

    with get_db() as db:
        gen = Generation(
            id=str(uuid.uuid4())[:8],
            user_id=user_id,
            prompt=prompt,
            code=code,
            score=score,
            passed=passed,
            iterations=iterations,
            journeys=journeys,
            tests=tests,
            static_analysis=static_analysis,
            runtime_result=runtime_result,
            judge_result=judge_result,
        )
        db.add(gen)
        db.commit()
        db.refresh(gen)
        return gen


def update_generation(generation_id: str, **kwargs) -> "Generation":
    """Update a generation record."""
    from .models import Generation

    with get_db() as db:
        gen = db.query(Generation).filter(Generation.id == generation_id).first()
        if gen:
            for key, value in kwargs.items():
                if hasattr(gen, key):
                    setattr(gen, key, value)
            db.commit()
            db.refresh(gen)
        return gen


def get_generation(generation_id: str) -> "Generation":
    """Get a generation by ID."""
    from .models import Generation

    with get_db() as db:
        return db.query(Generation).filter(Generation.id == generation_id).first()


def get_user_generations(user_id: str, limit: int = 50) -> list["Generation"]:
    """Get all generations for a user."""
    from .models import Generation

    with get_db() as db:
        return (
            db.query(Generation)
            .filter(Generation.user_id == user_id)
            .order_by(Generation.created_at.desc())
            .limit(limit)
            .all()
        )


def delete_generation(generation_id: str) -> bool:
    """Delete a generation by ID. Returns True if deleted."""
    from .models import Generation

    with get_db() as db:
        gen = db.query(Generation).filter(Generation.id == generation_id).first()
        if gen:
            db.delete(gen)
            db.commit()
            return True
        return False
