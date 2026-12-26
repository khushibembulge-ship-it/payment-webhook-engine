import time
from datetime import datetime, timedelta
from database import SessionLocal
import models

MAX_RETRIES = 3

def run_retry_worker():
    print("Retry Worker started! Watching retry_queue...")
    while True:
        db = SessionLocal()
        try:
            now = datetime.utcnow()
            # Find webhooks whose scheduled retry time has arrived
            pending_jobs = db.query(models.RetryQueue).filter(
                models.RetryQueue.next_retry_at <= now
            ).all()

            for job in pending_jobs:
                job.retry_count += 1
                print(f"[{now.strftime('%H:%M:%S')}] Retrying {job.idempotency_key} (Attempt {job.retry_count}/{MAX_RETRIES})...")

                # For demo: if retry_count reaches max, move to Dead-Letter Queue
                if job.retry_count >= MAX_RETRIES:
                    dlq_item = models.DeadLetterQueue(
                        idempotency_key=job.idempotency_key,
                        amount=job.amount,
                        reason=f"Failed after {MAX_RETRIES} retries: {job.last_error}"
                    )
                    db.add(dlq_item)
                    db.delete(job)
                    db.commit()
                    print(f"  -> Moved {job.idempotency_key} to DEAD_LETTER_QUEUE!")
                else:
                    # Exponential backoff: 2s, 4s, 8s...
                    wait_seconds = 2 ** (job.retry_count + 1)
                    job.next_retry_at = datetime.utcnow() + timedelta(seconds=wait_seconds)
                    db.commit()
                    print(f"  -> Still failing. Next retry in {wait_seconds} seconds.")
        finally:
            db.close()

        time.sleep(1)

if __name__ == "__main__":
    run_retry_worker()