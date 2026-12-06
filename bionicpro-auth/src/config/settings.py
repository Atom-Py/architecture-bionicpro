from pydantic import Field
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    HOST: str = Field("127.0.0.1", min_length=1)
    PORT: int = Field(8000, ge=1, le=65535)

    # This service and the frontend as the browser sees them
    PUBLIC_URL: str = Field("http://localhost:8000", min_length=1)
    FRONTEND_URL: str = Field("http://localhost:3000", min_length=1)

    API_URL: str = Field("http://localhost:8001", min_length=1)

    # The browser opens the login page at KEYCLOAK_PUBLIC_URL,
    # the service calls the token endpoint at KEYCLOAK_URL
    KEYCLOAK_URL: str = Field("http://localhost:8080", min_length=1)
    KEYCLOAK_PUBLIC_URL: str = Field("http://localhost:8080", min_length=1)
    KEYCLOAK_REALM: str = Field("reports-realm", min_length=1)
    KEYCLOAK_CLIENT_ID: str = Field("bionicpro-auth", min_length=1)
    KEYCLOAK_CLIENT_SECRET: str = Field(min_length=1)

    # The session outlives the access_token (2 minutes in Keycloak),
    # so an expired access_token is refreshed within the session
    SESSION_COOKIE_NAME: str = Field("session", min_length=1)
    SESSION_TTL_SECONDS: int = Field(1800, gt=0)
    LOGIN_TTL_SECONDS: int = Field(300, gt=0)
    TOKEN_REFRESH_LEEWAY_SECONDS: int = Field(10, ge=0)

    UPSTREAM_TIMEOUT_SECONDS: float = Field(30.0, gt=0)


settings = Settings()
