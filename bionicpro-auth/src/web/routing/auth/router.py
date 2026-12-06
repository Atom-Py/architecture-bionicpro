from logging import getLogger

from msgspec.json import Encoder
from robyn import Headers, Request, Response, SubRouter

from config.settings import settings
from models.schemas.errors import ErrorResponse
from services import auth
from services.keycloak import KeycloakError
from web import cookies

logger = getLogger(__name__)

auth_router = SubRouter(prefix="/auth")

_JSON = {"Content-Type": "application/json"}


@auth_router.get("/login")
def login() -> Response:
    return _redirect(auth.start_login())


@auth_router.get("/callback")
async def callback(request: Request, global_dependencies: dict[str, Encoder]) -> Response:
    encoder = global_dependencies["msgspec_json_encoder"]
    code = request.query_params.get("code", None)
    state = request.query_params.get("state", None)
    if not code or not state:
        return _error(encoder, 400, "code or state is missing")

    try:
        session_id = await auth.finish_login(code, state)
    except KeycloakError:
        logger.exception("code exchange failed")
        return _error(encoder, 502, "code exchange failed")
    if session_id is None:
        return _error(encoder, 400, "unknown or expired state")

    response = _redirect(settings.FRONTEND_URL)
    cookies.set_session(response, session_id)
    return response


@auth_router.get("/me")
async def me(request: Request, global_dependencies: dict[str, Encoder]) -> Response:
    encoder = global_dependencies["msgspec_json_encoder"]
    resumed = await auth.resume(cookies.session_id(request))
    if resumed is None:
        return unauthorized(encoder)

    session_id, session = resumed
    response = Response(
        status_code=200,
        headers=Headers(_JSON),
        body=encoder.encode(auth.user_info(session.access_token)),
    )
    cookies.set_session(response, session_id)
    return response


@auth_router.post("/logout")
async def logout(request: Request) -> Response:
    session_id = cookies.session_id(request)
    if session_id is not None:
        await auth.logout(session_id)
    response = Response(status_code=204, headers=Headers({}), body=b"")
    cookies.clear_session(response)
    return response


def unauthorized(encoder: Encoder) -> Response:
    response = _error(encoder, 401, "not authenticated")
    cookies.clear_session(response)
    return response


def _redirect(location: str) -> Response:
    return Response(status_code=302, headers=Headers({"Location": location}), body=b"")


def _error(encoder: Encoder, status_code: int, message: str) -> Response:
    return Response(
        status_code=status_code,
        headers=Headers(_JSON),
        body=encoder.encode(ErrorResponse(error=message)),
    )
