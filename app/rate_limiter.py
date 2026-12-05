
from collections import OrderedDict, deque
from time import monotonic
from math import ceil
from fastapi import HTTPException

MAX_ATTEMPTS = 5
WINDOW_SECONDS = 60

login_attempts = OrderedDict()


def cleanup_expired_ips(now: float):
    while login_attempts:
        oldest_ip, attempts = next(iter(login_attempts.items()))

        if now - attempts[-1] < WINDOW_SECONDS:
            break

        del login_attempts[oldest_ip]


def check_login_rate_limit(client_ip: str):
    now = monotonic()

    # Remove expired IP records
    cleanup_expired_ips(now)

    attempts = login_attempts.setdefault(client_ip, deque())

    # Remove expired login attempts
    while attempts and now - attempts[0] >= WINDOW_SECONDS:
        attempts.popleft()

    if len(attempts) >= MAX_ATTEMPTS:
        retry_after = ceil(WINDOW_SECONDS - (now - attempts[0]))

        raise HTTPException(
            status_code=429,
            detail="Too many login attempts. Try again later.",
            headers={"Retry-After": str(retry_after)}
        )

    attempts.append(now)

    # Keep recently active IP addresses at the end
    login_attempts.move_to_end(client_ip)
