from httpx import RequestError
from jwt import PyJWK, PyJWKError, PyJWTError, decode, get_unverified_header
from msgspec import Struct, ValidationError, convert, field

from config.settings import settings
from infra.http.client import client


class TokenError(Exception):
    pass


class _RealmAccess(Struct):
    roles: list[str] = []


class Claims(Struct):
    preferred_username: str
    azp: str
    realm_access: _RealmAccess = field(default_factory=_RealmAccess)


class TokenVerifier:
    """
    Checks access_token issued by Keycloak to bionicpro-auth.

    The signing keys come from the realm JWKS and are reloaded when
    a token has an unknown key id, for example after key rotation.
    """

    def __init__(self) -> None:
        self._keys: dict[str, PyJWK] = {}

    async def verify(self, token: str) -> Claims:
        key = await self._key(token)
        try:
            payload = decode(
                token,
                key,
                algorithms=["RS256"],
                issuer=settings.token_issuer,
                options={"require": ["exp", "iat", "iss"], "verify_aud": False},
            )
            claims = convert(payload, Claims)
        except (PyJWTError, ValidationError) as error:
            raise TokenError(str(error)) from error
        if claims.azp != settings.TOKEN_AUTHORIZED_PARTY:
            message = f"token issued to {claims.azp}"
            raise TokenError(message)
        return claims

    async def _key(self, token: str) -> PyJWK:
        try:
            key_id = get_unverified_header(token).get("kid", "")
        except PyJWTError as error:
            raise TokenError(str(error)) from error
        if key_id not in self._keys:
            await self._load_keys()
        key = self._keys.get(key_id)
        if key is None:
            message = "unknown signing key"
            raise TokenError(message)
        return key

    async def _load_keys(self) -> None:
        try:
            response = await client.request("GET", settings.jwks_url)
            response.raise_for_status()
            keys = {}
            for data in response.json()["keys"]:
                if data.get("use") == "sig" and data.get("alg") == "RS256":
                    keys[data["kid"]] = PyJWK(data)
        except (RequestError, PyJWKError, KeyError, ValueError) as error:
            message = f"keycloak keys are unavailable: {error}"
            raise TokenError(message) from error
        self._keys = keys


verifier = TokenVerifier()
