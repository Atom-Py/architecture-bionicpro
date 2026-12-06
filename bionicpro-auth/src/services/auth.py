from base64 import urlsafe_b64decode
from logging import getLogger
from secrets import token_urlsafe
from time import monotonic

from msgspec import Struct, field
from msgspec.json import decode

from config.settings import settings
from models.schemas.auth import UserInfo
from services import keycloak
from services.keycloak import KeycloakError
from services.sessions import Session, sessions

logger = getLogger(__name__)

# Logins waiting for the callback: state -> (code_verifier, start time)
_logins: dict[str, tuple[str, float]] = {}


class _RealmAccess(Struct):
    roles: list[str] = []


class _Claims(Struct):
    preferred_username: str
    name: str = ""
    email: str = ""
    realm_access: _RealmAccess = field(default_factory=_RealmAccess)


def start_login() -> str:
    """
    Keycloak login URL with a new state and PKCE code challenge.
    """

    now = monotonic()
    ttl = settings.LOGIN_TTL_SECONDS
    expired = [s for s, (_, started) in _logins.items() if started + ttl <= now]
    for state in expired:
        del _logins[state]
    state = token_urlsafe(32)
    code_verifier, code_challenge = keycloak.pkce_pair()
    _logins[state] = (code_verifier, now)
    return keycloak.authorization_url(state, code_challenge)


async def finish_login(code: str, state: str) -> str | None:
    """
    Exchanges the code for tokens and creates a session.

    Returns the session id, None for an unknown or expired state.
    """

    login = _logins.pop(state, None)
    if login is None:
        return None
    code_verifier, started = login
    if started + settings.LOGIN_TTL_SECONDS <= monotonic():
        return None
    tokens = await keycloak.exchange_code(code, code_verifier)
    return sessions.create(tokens)


async def resume(session_id: str | None) -> tuple[str, Session] | None:
    """
    Checks the session before a request to a protected resource.

    An expiring access_token is refreshed with the refresh_token. Then
    the tokens are moved to a new session id against session fixation.
    """

    if session_id is None:
        return None
    session = sessions.get(session_id)
    if session is None:
        return None
    if session.access_expires_at - settings.TOKEN_REFRESH_LEEWAY_SECONDS <= monotonic():
        try:
            tokens = await keycloak.refresh(sessions.refresh_token(session))
        except KeycloakError as error:
            logger.warning("refresh failed, the session is closed: %s", error)
            sessions.delete(session_id)
            return None
        sessions.update_tokens(session_id, tokens)
        logger.info("access_token refreshed")
    return sessions.rotate(session_id)


async def logout(session_id: str) -> None:
    session = sessions.delete(session_id)
    if session is None:
        return
    try:
        await keycloak.logout(sessions.refresh_token(session))
    except KeycloakError as error:
        logger.warning("keycloak logout failed: %s", error)


def user_info(access_token: str) -> UserInfo:
    """
    User from the access_token claims.

    The token came straight from the Keycloak token endpoint, the API
    checks its signature on every request.
    """

    payload = access_token.split(".")[1]
    claims = decode(urlsafe_b64decode(payload + "=" * (-len(payload) % 4)), type=_Claims)
    return UserInfo(
        username=claims.preferred_username,
        name=claims.name,
        email=claims.email,
        roles=claims.realm_access.roles,
    )
