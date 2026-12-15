"""
6-digit OTP stored in Redis (Django cache) for 300 seconds.
Key idea: we never store OTPs in the database - they expire by themselves.
"""
import secrets

from django.conf import settings
from django.core.cache import cache
from django.core.mail import send_mail


def _key(user_id) -> str:
    return f"otp:{user_id}"


def generate_and_send_otp(user) -> None:
    code = f"{secrets.randbelow(1_000_000):06d}"
    cache.set(_key(user.id), code, timeout=settings.OTP_TTL_SECONDS)
    send_mail(
        subject="Your RevoCart verification code",
        message=f"Your OTP is {code}. It expires in 5 minutes.",
        from_email=None,  # uses DEFAULT_FROM_EMAIL
        recipient_list=[user.email],
    )


def verify_otp(user, code: str) -> bool:
    stored = cache.get(_key(user.id))
    if stored and secrets.compare_digest(stored, str(code)):
        cache.delete(_key(user.id))  # one-time use
        return True
    return False
