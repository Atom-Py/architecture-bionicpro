from datetime import date
from logging import getLogger

from msgspec.json import Encoder
from robyn import Headers, Request, Response, SubRouter

from config.settings import settings
from models.schemas.errors import ErrorResponse
from services import reports
from services.reports import ReportsError
from services.tokens import TokenError, verifier

logger = getLogger(__name__)

reports_router = SubRouter(prefix="/reports")

_JSON = {"Content-Type": "application/json"}


@reports_router.get("")
async def get_report(request: Request, global_dependencies: dict[str, Encoder]) -> Response:
    """
    CDN link to the report of the user the access_token belongs to.

    There is no user parameter: a user gets only the own report.
    """

    encoder = global_dependencies["msgspec_json_encoder"]
    header = request.headers.get("authorization") or ""
    scheme, _, token = header.partition(" ")
    if scheme.lower() != "bearer" or not token:
        return _error(encoder, 401, "access token is required")
    try:
        claims = await verifier.verify(token)
    except TokenError as error:
        logger.warning("token rejected: %s", error)
        return _error(encoder, 401, "invalid access token")
    if settings.REPORTS_ROLE not in claims.realm_access.roles:
        return _error(encoder, 403, f"role {settings.REPORTS_ROLE} is required")

    try:
        date_from, date_to = _period(request)
    except ValueError as error:
        return _error(encoder, 400, str(error))

    try:
        link = await reports.report_link(claims.preferred_username, date_from, date_to)
    except ReportsError:
        logger.exception("report failed")
        return _error(encoder, 502, "reports storage is unavailable")
    return Response(status_code=200, headers=Headers(_JSON), body=encoder.encode(link))


def _period(request: Request) -> tuple[date | None, date | None]:
    try:
        date_from, date_to = (
            date.fromisoformat(value) if value else None
            for value in (
                request.query_params.get("date_from", None),
                request.query_params.get("date_to", None),
            )
        )
    except ValueError as error:
        message = "dates must be in YYYY-MM-DD format"
        raise ValueError(message) from error
    if date_from is not None and date_to is not None and date_from > date_to:
        message = "date_from is after date_to"
        raise ValueError(message)
    return date_from, date_to


def _error(encoder: Encoder, status_code: int, message: str) -> Response:
    headers = dict(_JSON)
    if status_code == 401:
        headers["WWW-Authenticate"] = "Bearer"
    return Response(
        status_code=status_code,
        headers=Headers(headers),
        body=encoder.encode(ErrorResponse(error=message)),
    )
