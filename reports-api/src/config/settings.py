from pydantic import Field
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    HOST: str = Field("127.0.0.1", min_length=1)
    PORT: int = Field(8000, ge=1, le=65535)

    # Keycloak puts the address the user logged in at into the token
    # issuer, the API loads the signing keys at KEYCLOAK_URL
    KEYCLOAK_URL: str = Field("http://localhost:8080", min_length=1)
    KEYCLOAK_PUBLIC_URL: str = Field("http://localhost:8080", min_length=1)
    KEYCLOAK_REALM: str = Field("reports-realm", min_length=1)
    TOKEN_AUTHORIZED_PARTY: str = Field("bionicpro-auth", min_length=1)
    REPORTS_ROLE: str = Field("prothetic_user", min_length=1)

    CLICKHOUSE_URL: str = Field("http://localhost:8123", min_length=1)
    CLICKHOUSE_DATABASE: str = Field("reports", min_length=1)
    CLICKHOUSE_USER: str = Field(min_length=1)
    CLICKHOUSE_PASSWORD: str = Field(min_length=1)

    DEFAULT_PERIOD_DAYS: int = Field(30, gt=0)
    UPSTREAM_TIMEOUT_SECONDS: float = Field(30.0, gt=0)

    @property
    def token_issuer(self) -> str:
        return f"{self.KEYCLOAK_PUBLIC_URL}/realms/{self.KEYCLOAK_REALM}"

    @property
    def jwks_url(self) -> str:
        return f"{self.KEYCLOAK_URL}/realms/{self.KEYCLOAK_REALM}/protocol/openid-connect/certs"


settings = Settings()
