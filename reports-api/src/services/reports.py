from datetime import UTC, date, datetime, timedelta

from httpx import HTTPStatusError, RequestError
from msgspec import DecodeError, Struct, ValidationError, convert
from msgspec.json import decode

from config.settings import settings
from infra.http.client import client
from models.schemas.reports import Report, ReportDay

PROCESSED_SQL = "SELECT maxOrNull(processed_date) AS processed_until FROM etl_progress FINAL"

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
    FROM user_reports FINAL
    WHERE username = {username:String}
        AND report_date BETWEEN {date_from:Date} AND {date_to:Date}
    ORDER BY report_date, prosthesis_id
"""


class ReportsError(Exception):
    pass


class _Processed(Struct):
    processed_until: date | None


class _Result(Struct):
    data: list[dict[str, object]]


async def build_report(username: str, date_from: date | None, date_to: date | None) -> Report:
    """
    Report of the user from the data mart for the requested period.

    The period ends with the last day Airflow has processed: days after
    it are not in the mart yet and are not returned.
    """

    rows = await _query(PROCESSED_SQL, {})
    processed = _convert(rows, list[_Processed])[0].processed_until
    period_to = date_to or processed or datetime.now(UTC).date()
    period_from = date_from or period_to - timedelta(days=settings.DEFAULT_PERIOD_DAYS - 1)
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
