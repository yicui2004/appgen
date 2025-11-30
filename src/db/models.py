"""SQLAlchemy models for AppGen."""

from datetime import datetime
from sqlalchemy import Column, String, Text, Float, Boolean, DateTime, ForeignKey, JSON, Integer
from sqlalchemy.orm import declarative_base, relationship

Base = declarative_base()


class User(Base):
    """User account."""
    __tablename__ = "users"

    id = Column(String(36), primary_key=True)
    email = Column(String(255), unique=True, nullable=False)
    password_hash = Column(String(255), nullable=False)  # Fake auth, store plaintext
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    generations = relationship("Generation", back_populates="user")

    def __repr__(self):
        return f"<User {self.email}>"


class Generation(Base):
    """A code generation result."""
    __tablename__ = "generations"

    id = Column(String(36), primary_key=True)
    user_id = Column(String(36), ForeignKey("users.id"), nullable=False)
    prompt = Column(Text, nullable=False)
    code = Column(Text)
    score = Column(Float)
    passed = Column(Boolean, default=False)
    iterations = Column(Integer, default=1)

    # Metadata
    journeys = Column(JSON)  # User journeys generated
    tests = Column(JSON)  # Runtime tests generated
    static_analysis = Column(JSON)  # Static analysis results
    runtime_result = Column(JSON)  # Runtime execution results
    judge_result = Column(JSON)  # LLM judge evaluation

    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    user = relationship("User", back_populates="generations")

    def __repr__(self):
        return f"<Generation {self.id}: {self.prompt[:30]}...>"

    def to_dict(self) -> dict:
        """Convert to dictionary for API responses."""
        return {
            "id": self.id,
            "user_id": self.user_id,
            "prompt": self.prompt,
            "code": self.code,
            "score": self.score,
            "passed": self.passed,
            "iterations": self.iterations,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
