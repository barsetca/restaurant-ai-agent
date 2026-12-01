import base64
import binascii
import hashlib
import hmac
import secrets
import time

CSRF_TTL_SECONDS = 900


def credentials_match(
    supplied_username: str,
    supplied_password: str,
    expected_username: str,
    expected_password: str,
) -> bool:
    supplied_user = hashlib.sha256(supplied_username.encode()).digest()
    expected_user = hashlib.sha256(expected_username.encode()).digest()
    supplied_pass = hashlib.sha256(supplied_password.encode()).digest()
    expected_pass = hashlib.sha256(expected_password.encode()).digest()
    return hmac.compare_digest(supplied_user, expected_user) & hmac.compare_digest(
        supplied_pass, expected_pass
    )


def create_csrf_token(
    secret: str, username: str, action: str, *, now: int | None = None
) -> str:
    expires = (int(time.time()) if now is None else now) + CSRF_TTL_SECONDS
    payload = f"{expires}:{username}:{action}:{secrets.token_urlsafe(16)}"
    signature = hmac.new(secret.encode(), payload.encode(), hashlib.sha256).hexdigest()
    return base64.urlsafe_b64encode(f"{payload}:{signature}".encode()).decode()


def verify_csrf_token(
    token: str,
    secret: str,
    username: str,
    action: str,
    *,
    now: int | None = None,
) -> bool:
    try:
        decoded = base64.b64decode(
            token.encode(), altchars=b"-_", validate=True
        ).decode()
        expires_text, token_user, token_action, _nonce, signature = decoded.split(
            ":", 4
        )
        expires = int(expires_text)
        payload = decoded.rsplit(":", 1)[0]
        expected = hmac.new(
            secret.encode(), payload.encode(), hashlib.sha256
        ).hexdigest()
        current = int(time.time()) if now is None else now
        valid = current <= expires <= current + CSRF_TTL_SECONDS
        valid &= hmac.compare_digest(token_user, username)
        valid &= hmac.compare_digest(token_action, action)
        valid &= hmac.compare_digest(signature, expected)
        return bool(valid)
    except (ValueError, UnicodeDecodeError, binascii.Error):
        return False
