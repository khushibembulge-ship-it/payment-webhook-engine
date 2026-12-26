# API Rate Limiter & Webhook Retry Engine (No-Duplicate Payment Simulator)

A backend service built with **FastAPI** and **MySQL** that simulates how fintech platforms (like Razorpay or Swiggy) handle unreliable payment webhooks without ever double-charging a customer or losing a failed payment.

---

## The Problem It Solves
When a payment succeeds over UPI, a payment gateway sends a webhook (`"Payment Success"`) to the merchant server. Due to network glitches, the same webhook can arrive multiple times—or fail completely if the merchant server is temporarily down.

This project solves both problems with three core backend patterns:

1. **Idempotency Keys (No Double Charges):** Every payment carries a unique `idempotency_key` (e.g., `pay_123`), enforced with a `UNIQUE` constraint in MySQL. Duplicate deliveries are safely ignored and return `"duplicate_ignored"`.
2. **Retry Queue with Exponential Backoff:** Failed webhooks (`simulate_failure: true`) are stored in a `retry_queue` table. A background worker (`worker.py`) retries them with increasing delays (**2s → 4s → 8s**) instead of spamming the server.
3. **Dead-Letter Queue (DLQ):** If a webhook still fails after 3 retry attempts, it is moved to the `dead_letter_queue` table with the failure reason so engineers can inspect it later without losing the transaction.
4. **Sliding-Window API Rate Limiter:** Protects the webhook endpoint by limiting each client IP to **5 requests per 10 seconds**, returning `429 Too Many Requests` on overflow.

---

## Tech Stack
* **Backend:** Python, FastAPI, Uvicorn
* **Database:** MySQL, SQLAlchemy ORM, PyMySQL
* **Architecture:** Idempotency, Background Polling Worker, Exponential Backoff, Dead-Letter Queue, Rate Limiting

---

## Project Structure
```text
payment-webhook-engine/
├── main.py          # FastAPI server, rate limiter, and webhook endpoint
├── database.py      # MySQL connection & session setup
├── models.py        # SQLAlchemy models (payments, retry_queue, dead_letter_queue)
├── worker.py        # Background retry engine with exponential backoff
└── .gitignore
