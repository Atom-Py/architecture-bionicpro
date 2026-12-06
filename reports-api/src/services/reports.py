from datetime import UTC, date, datetime, timedelta
from time import monotonic
from urllib.parse import quote

from httpx import HTTPStatusError, RequestError
from msgspec import DecodeError, Struct, ValidationError, convert
from msgspec.json import decode, encode

from config.settings import settings
from infra.http.client import client
from models.schemas.reports import Report, ReportDay, ReportLink
from services.cdn import signed_url
from services.storage import StorageError, storage

# The data version changes after a DAG run and after a CRM change that
# reaches the mart: an update raises the LSN, a delete changes the count
ETL_STATE_SQL = """
    SELECT
        e.processed_until AS processed_until,
        lower(hex(cityHash64(e.finished_at, m.crm_version, m.mart_rows))) AS version
    FROM
    (
        SELECT maxOrNull(processed_date) AS processed_until, max(finished_at) AS finished_at
        FROM etl_progress FINAL
    ) AS e
    CROSS JOIN
    (
        SELECT max(crm_version) AS crm_version, count() AS mart_rows
        FROM report_mart
    ) AS m
"""

DAYS_SQL = """
    SELECT
        report_date,
        prosthesis_id,
        model,
        serial_number,
        full_name,
        movements,
        avg_reaction_ms,
        max_reaction_ms,
        errors,
        avg_battery_pct
    FROM report_mart
    WHERE username = {username:String}
        AND report_date BETWEEN {date_from:Date} AND {date_to:Date}
    ORDER BY report_date, prosthesis_id
"""


class ReportsError(Exception):
    pass


class _EtlState(Struct):
    processed_until: date | None
    version: str


class _Result(Struct):
    data: list[dict[str, object]]


# ETL state with the time it was read
_state_cache: dict[str, tuple[float, _EtlState]] = {}


async def report_link(username: str, date_from: date | None, date_to: date | None) -> ReportLink:
    """
    CDN link to the report of the user for the requested period.

    The S3 key holds the user, the period and the data version: a report
    is built from the data mart only when S3 has no object for the key,
    after a new DAG run or a CRM change the key and the CDN link change.
    """

    state = await _etl_state()
    period_to = date_to or state.processed_until or datetime.now(UTC).date()
    period_from = date_from or period_to - timedelta(days=settings.DEFAULT_PERIOD_DAYS - 1)
    key = f"{quote(username, safe='._-')}/{period_from}_{period_to}/{state.version}.json"
    try:
        if not await storage.exists(key):
            report = await _build_report(username, period_from, period_to, state.processed_until)
            await storage.put(key, encode(report))
    except StorageError as error:
        message = f"report storage failed: {error}"
        raise ReportsError(message) from error
    url, expires_at = signed_url(key)
    return ReportLink(url=url, expires_at=expires_at)


async def _etl_state() -> _EtlState:
    cached = _state_cache.get("state")
    if cached is not None and monotonic() - cached[0] < settings.ETL_STATE_TTL_SECONDS:
        return cached[1]
    state = _convert(await _query(ETL_STATE_SQL, {}), list[_EtlState])[0]
    _state_cache["state"] = (monotonic(), state)
    return state


async def _build_report(
    username: str,
    period_from: date,
    period_to: date,
    processed: date | None,
) -> Report:
    """
    Report of the user from the data mart for the period.

    The period ends with the last day Airflow has processed: days after
    it are not in the mart yet and are not returned.
    """

    days: list[ReportDay] = []
    if processed is not None and period_from <= processed:
        rows = await _query(
            DAYS_SQL,
            {
                "username": username,
                "date_from": period_from.isoformat(),
                "date_to": min(period_to, processed).isoformat(),
            },
        )
        days = _convert(rows, list[ReportDay])
    return Report(
        username=username,
        date_from=period_from,
        date_to=period_to,
        processed_until=processed,
        days=days,
    )


def _convert[T](rows: list[dict[str, object]], row_type: type[T]) -> T:
    try:
        return convert(rows, row_type, strict=False)
    except ValidationError as error:
        message = f"unexpected clickhouse result: {error}"
        raise ReportsError(message) from error


async def _query(sql: str, parameters: dict[str, str]) -> list[dict[str, object]]:
    """
    Read-only query with bound parameters to the ClickHouse HTTP API.
    """

    params = {"database": settings.CLICKHOUSE_DATABASE, "readonly": "1"}
    params.update({f"param_{name}": value for name, value in parameters.items()})
    try:
        response = await client.request(
            "POST",
            settings.CLICKHOUSE_URL,
            params=params,
            headers={
                "X-ClickHouse-User": settings.CLICKHOUSE_USER,
                "X-ClickHouse-Key": settings.CLICKHOUSE_PASSWORD,
            },
            content=f"{sql} FORMAT JSON",
        )
        response.raise_for_status()
        return decode(response.content, type=_Result).data
    except (RequestError, HTTPStatusError, DecodeError, ValidationError) as error:
        message = f"clickhouse query failed: {error}"
        raise ReportsError(message) from error
