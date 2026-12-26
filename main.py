import time
from collections import defaultdict
from datetime import datetime, timedelta
from fastapi import FastAPI, Depends, Request, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from database import engine, Base, get_db
import models

Base.metadata.create_all(bind=engine)

app = FastAPI(title="No-Duplicate Payment Webhook Engine")

# Simple In-Memory Rate Limiter (5 requests per 10 seconds per IP)
RATE_LIMIT = 5
WINDOW_SECONDS = 10
request_history = defaultdict(list)

def check_rate_limit(request: Request):
    client_ip = request.client.host if request.client else "unknown"
    now = time.time()

    # Keep only timestamps within the last 10 seconds
    request_history[client_ip] = [
        ts for ts in request_history[client_ip] if now - ts < WINDOW_SECONDS
    ]

    if len(request_history[client_ip]) >= RATE_LIMIT:
        raise HTTPException(
            status_code=429,
            detail=f"Rate limit exceeded! Max {RATE_LIMIT} requests per {WINDOW_SECONDS} seconds."
        )

    request_history[client_ip].append(now)


class PaymentWebhook(BaseModel):
    idempotency_key: str
    amount: float
    simulate_failure: bool = False


@app.get("/")
def health_check():
    return {"status": "Server is running and connected to MySQL!"}


@app.post("/webhook/payment")
def receive_payment_webhook(
    payload: PaymentWebhook,
    request: Request,
    db: Session = Depends(get_db)
):
    # 0. Rate Limiter check
    check_rate_limit(request)

    # 1. Idempotency check
    existing_payment = db.query(models.Payment).filter(
        models.Payment.idempotency_key == payload.idempotency_key
    ).first()

    if existing_payment:
        return {
            "status": "duplicate_ignored",
            "message": f"Payment {payload.idempotency_key} was already processed! No double charge.",
            "idempotency_key": payload.idempotency_key,
            "amount": existing_payment.amount
        }

    # 2. If server fails, push to Retry Queue (starts with 2s backoff)
    if payload.simulate_failure:
        retry_item = models.RetryQueue(
            idempotency_key=payload.idempotency_key,
            amount=payload.amount,
            retry_count=0,
            next_retry_at=datetime.utcnow() + timedelta(seconds=2),
            last_error="Simulated downstream server timeout"
        )
        db.add(retry_item)
        db.commit()
        return {
            "status": "queued_for_retry",
            "message": f"Server busy! {payload.idempotency_key} saved to retry_queue (first retry in 2s)."
        }

    # 3. Normal success path
    new_payment = models.Payment(
        idempotency_key=payload.idempotency_key,
        amount=payload.amount,
        status="PROCESSED"
    )
    db.add(new_payment)
    try:
        db.commit()
        db.refresh(new_payment)
    except IntegrityError:
        db.rollback()
        return {
            "status": "duplicate_ignored",
            "message": f"Payment {payload.idempotency_key} was already processed (race condition caught)."
        }

    return {
        "status": "success",
        "message": f"Payment {payload.idempotency_key} for ₹{payload.amount} processed successfully!",
        "payment_id": new_payment.id
    }