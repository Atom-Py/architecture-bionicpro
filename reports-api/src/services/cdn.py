from base64 import urlsafe_b64encode
from datetime import UTC, datetime
from hashlib import md5
from time import time
from urllib.parse import quote

from config.settings import settings


def signed_url(key: str) -> tuple[str, datetime]:
    """
    CDN link to a report object for the nginx secure_link check.

    The hash covers the expiry time, the path and the shared secret,
    nginx serves the object only with a valid hash before the expiry.
    """

    expires = int(time()) + settings.CDN_LINK_TTL_SECONDS
    path = f"/{settings.S3_BUCKET}/{key}"
    # nginx secure_link needs MD5, the secret makes it unforgeable
    payload = f"{expires}{path} {settings.CDN_LINK_SECRET}".encode()
    digest = md5(payload).digest()  # ruff: ignore[hashlib-insecure-hash-function]
    token = urlsafe_b64encode(digest).rstrip(b"=").decode()
    url = f"{settings.CDN_URL}{quote(path)}?md5={token}&expires={expires}"
    return url, datetime.fromtimestamp(expires, UTC)
