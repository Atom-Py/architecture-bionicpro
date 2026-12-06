from logging import getLogger

from httpx import RequestError
from msgspec.json import Encoder
from robyn import Headers, Request, Response, SubRouter

from config.settings import settings
from infra.http.client import client
from models.schemas.errors import ErrorResponse
from services import auth
from web import cookies
from web.routing.auth.router import unauthorized

logger = getLogger(__name__)

api_router = SubRouter(prefix="/api")

# Hop-by-hop headers are not forwarded, see RFC 9110. The session cookie
# stays here, the API gets the access_token instead
_SKIP_REQUEST_HEADERS = frozenset(
    {
        "host",
        "connection",
        "keep-alive",
        "transfer-encoding",
        "upgrade",
        "content-length",
        "cookie",
        "authorization",
    },
)
_SKIP_RESPONSE_HEADERS = frozenset(
    {
        "connection",
        "keep-alive",
        "transfer-encoding",
        "upgrade",
        "content-length",
        "content-encoding",
        "set-cookie",
    },
)


@api_router.get("/*subpath")
async def forward_get(request: Request, global_dependencies: dict[str, Encoder]) -> Response:
    """
    Request of the user to the API with the access_token of the session.
    """

    encoder = global_dependencies["msgspec_json_encoder"]
    resumed = await auth.resume(cookies.session_id(request))
    if resumed is None:
        return unauthorized(encoder)

    session_id, session = resumed
    response = await _forward(request, session.access_token, encoder)
    cookies.set_session(response, session_id)
    return response


async def _forward(request: Request, access_token: str, encoder: Encoder) -> Response:
    headers = {
        name: value
        for name, value in request.headers.to_dict().items()
        if name.lower() not in _SKIP_REQUEST_HEADERS
    }
    headers["Authorization"] = f"Bearer {access_token}"
    try:
        upstream = await client.request(
            request.method,
            f"{settings.API_URL}{request.url.path.removeprefix('/api')}",
            params=request.query_params.to_dict(),
            headers=headers,
        )
    except RequestError as error:
        logger.warning("api is unavailable: %s", error)
        return Response(
            status_code=502,
            headers=Headers({"Content-Type": "application/json"}),
            body=encoder.encode(ErrorResponse(error="api is unavailable")),
        )

    return Response(
        status_code=upstream.status_code,
        headers=Headers(
            {
                name: value
                for name, value in upstream.headers.items()
                if name.lower() not in _SKIP_RESPONSE_HEADERS
                and not name.lower().startswith("access-control-")
            },
        ),
        body=upstream.content,
    )
