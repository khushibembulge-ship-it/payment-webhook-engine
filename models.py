from datetime import datetime
from sqlalchemy import Column, Integer, String, Float, DateTime, Text
from database import Base

class Payment(Base):
    __tablename__ = "payments"

    id = Column(Integer, primary_key=True, index=True)
    idempotency_key = Column(String(100), unique=True, index=True, nullable=False)
    amount = Column(Float, nullable=False)
    status = Column(String(50), default="PROCESSED")
    created_at = Column(DateTime, default=datetime.utcnow)


class RetryQueue(Base):
    __tablename__ = "retry_queue"

    id = Column(Integer, primary_key=True, index=True)
    idempotency_key = Column(String(100), index=True, nullable=False)
    amount = Column(Float, nullable=False)
    retry_count = Column(Integer, default=0)
    next_retry_at = Column(DateTime, default=datetime.utcnow)
    last_error = Column(Text, nullable=True)


class DeadLetterQueue(Base):
    __tablename__ = "dead_letter_queue"

    id = Column(Integer, primary_key=True, index=True)
    idempotency_key = Column(String(100), index=True, nullable=False)
    amount = Column(Float, nullable=False)
    reason = Column(Text, nullable=True)
    failed_at = Column(DateTime, default=datetime.utcnow)