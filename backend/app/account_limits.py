from hashlib import sha256
from math import ceil
from threading import Lock
from time import monotonic

from fastapi import HTTPException, Request

WINDOW_SECONDS = 15 * 60
MAX_BUCKETS = 20_000


class AccountLimiter:
    def __init__(self):
        self.buckets = {}
        self.lock = Lock()
        self.next_cleanup = 0

    def consume(self, rules):
        now = monotonic()
        with self.lock:
            if now >= self.next_cleanup:
                self.buckets = {key: bucket for key, bucket in self.buckets.items() if bucket[1] > now}
                self.next_cleanup = now + 60
            updates = {}
            retry_after = 0
            for key, maximum in rules:
                count, expires = self.buckets.get(key, (0, now + WINDOW_SECONDS))
                if expires <= now:
                    count, expires = 0, now + WINDOW_SECONDS
                if count >= maximum:
                    retry_after = max(retry_after, ceil(expires - now))
                updates[key] = (count + 1, expires)
            if retry_after:
                self.reject(retry_after)
            if len(self.buckets) + len(updates.keys() - self.buckets.keys()) > MAX_BUCKETS:
                self.reject(60)
            self.buckets.update(updates)

    @staticmethod
    def reject(wait):
        raise HTTPException(429, "Too many account requests. Try again later.",
                            headers={"Retry-After": str(wait)})


account_limiter = AccountLimiter()


def limit_account_request(request: Request, action: str, email: str):
    address = request.client.host if request.client else "unknown"
    email_key = sha256(email.lower().encode()).hexdigest()
    ip_limit, email_limit = (20, 8) if action == "login" else (5, 3)
    account_limiter.consume((
        ((action, "address", address), ip_limit),
        ((action, "account", email_key), email_limit),
    ))
