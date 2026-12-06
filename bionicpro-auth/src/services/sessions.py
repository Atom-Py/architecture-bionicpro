from dataclasses import dataclass
from secrets import token_urlsafe
from time import monotonic

from cryptography.fernet import Fernet

from config.settings import settings
from services.keycloak import Tokens


@dataclass
class Session:
    access_token: str
    access_expires_at: float
    refresh_token: bytes
    expires_at: float


class SessionStore:
    """
    Sessions in the memory of the process.

    The access_token is kept as is, the refresh_token is encrypted with
    a key that is created at startup and never leaves the process.
    """

    def __init__(self) -> None:
        self._sessions: dict[str, Session] = {}
        self._fernet = Fernet(Fernet.generate_key())

    def create(self, tokens: Tokens) -> str:
        self._drop_expired()
        session_id = token_urlsafe(32)
        self._sessions[session_id] = self._session(tokens)
        return session_id

    def get(self, session_id: str) -> Session | None:
        session = self._sessions.get(session_id)
        if session is None:
            return None
        if session.expires_at <= monotonic():
            del self._sessions[session_id]
            return None
        return session

    def update_tokens(self, session_id: str, tokens: Tokens) -> None:
        self._sessions[session_id] = self._session(tokens)

    def rotate(self, session_id: str) -> tuple[str, Session]:
        """
        Moves the tokens to a new session id, the old id stops working.
        """

        session = self._sessions.pop(session_id)
        session.expires_at = monotonic() + settings.SESSION_TTL_SECONDS
        new_id = token_urlsafe(32)
        self._sessions[new_id] = session
        return new_id, session

    def delete(self, session_id: str) -> Session | None:
        return self._sessions.pop(session_id, None)

    def refresh_token(self, session: Session) -> str:
        return self._fernet.decrypt(session.refresh_token).decode()

    def _session(self, tokens: Tokens) -> Session:
        now = monotonic()
        return Session(
            access_token=tokens.access_token,
            access_expires_at=now + tokens.expires_in,
            refresh_token=self._fernet.encrypt(tokens.refresh_token.encode()),
            expires_at=now + settings.SESSION_TTL_SECONDS,
        )

    def _drop_expired(self) -> None:
        now = monotonic()
        expired = [sid for sid, session in self._sessions.items() if session.expires_at <= now]
        for session_id in expired:
            del self._sessions[session_id]


sessions = SessionStore()
