from base64 import urlsafe_b64encode
from hashlib import sha256
from secrets import token_urlsafe
from urllib.parse import urlencode

from httpx import RequestError, Response
from msgspec import Struct
from msgspec.json import decode

from config.settings import settings
from infra.http.client import client


class Tokens(Struct):
    access_token: str
    expires_in: int
    refresh_token: str
    refresh_expires_in: int


class KeycloakError(Exception):
    pass


def pkce_pair() -> tuple[str, str]:
    """
    Code verifier and its S256 code challenge, RFC 7636.
    """

    verifier = token_urlsafe(64)
    challenge = urlsafe_b64encode(sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    return verifier, challenge


def authorization_url(state: str, code_challenge: str) -> str:
    query = urlencode(
        {
            "client_id": settings.KEYCLOAK_CLIENT_ID,
            "response_type": "code",
            "scope": "openid",
            "redirect_uri": _redirect_uri(),
            "state": state,
            "code_challenge": code_challenge,
            "code_challenge_method": "S256",
        },
    )
    return f"{settings.KEYCLOAK_PUBLIC_URL}{_oidc_path()}/auth?{query}"


async def exchange_code(code: str, code_verifier: str) -> Tokens:
    return await _tokens(
        {
            "grant_type": "authorization_code",
            "code": code,
            "code_verifier": code_verifier,
            "redirect_uri": _redirect_uri(),
        },
    )


async def refresh(refresh_token: str) -> Tokens:
    return await _tokens({"grant_type": "refresh_token", "refresh_token": refresh_token})


async def logout(refresh_token: str) -> None:
    """
    Ends the user session in Keycloak, the refresh_token stops working.
    """

    response = await _post("logout", {"refresh_token": refresh_token})
    if response.status_code != 204:
        message = f"logout returned {response.status_code}: {response.text}"
        raise KeycloakError(message)


async def _tokens(form: dict[str, str]) -> Tokens:
    response = await _post("token", form)
    if response.status_code != 200:
        message = f"token endpoint returned {response.status_code}: {response.text}"
        raise KeycloakError(message)
    return decode(response.content, type=Tokens)


async def _post(endpoint: str, form: dict[str, str]) -> Response:
    try:
        return await client.request(
            "POST",
            f"{settings.KEYCLOAK_URL}{_oidc_path()}/{endpoint}",
            data={
                "client_id": settings.KEYCLOAK_CLIENT_ID,
                "client_secret": settings.KEYCLOAK_CLIENT_SECRET,
                **form,
            },
        )
    except RequestError as error:
        message = f"keycloak is unavailable: {error}"
        raise KeycloakError(message) from error


def _oidc_path() -> str:
    return f"/realms/{settings.KEYCLOAK_REALM}/protocol/openid-connect"


def _redirect_uri() -> str:
    return f"{settings.PUBLIC_URL}/auth/callback"
