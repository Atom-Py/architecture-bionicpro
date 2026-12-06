"""
Daily ETL for BionicPRO reports into ClickHouse.

A run at 01:00 processes the previous day: the telemetry of the day
from the telemetry DB, then a refresh of the report_mart view and the
day into etl_progress. CRM data reaches ClickHouse by CDC (Debezium,
Kafka), the DAG does not read the CRM DB.
"""

from datetime import date, timedelta

from airflow.providers.postgres.hooks.postgres import PostgresHook
from airflow.sdk import BaseHook, dag, get_current_context, task
from clickhouse_connect import get_client
from clickhouse_connect.driver.client import Client
from pendulum import datetime

TELEMETRY_SQL = """
    SELECT prosthesis_id, recorded_at, movement, reaction_ms, battery_pct, error_code
    FROM telemetry
    WHERE recorded_at >= %(start)s AND recorded_at < %(end)s
"""

TELEMETRY_COLUMNS = [
    "prosthesis_id",
    "recorded_at",
    "movement",
    "reaction_ms",
    "battery_pct",
    "error_code",
]


def report_day() -> date:
    """
    The day a run processes: the day before its logical date.
    """

    return (get_current_context()["logical_date"] - timedelta(days=1)).date()


def clickhouse() -> Client:
    conn = BaseHook.get_connection("clickhouse")
    return get_client(
        host=conn.host,
        port=conn.port,
        username=conn.login,
        password=conn.password,
        database=conn.schema,
    )


@dag(
    dag_id="bionicpro_reports",
    schedule="0 1 * * *",
    start_date=datetime(2026, 11, 24, tz="UTC"),
    catchup=True,
    max_active_runs=1,
    is_paused_upon_creation=False,
    default_args={"depends_on_past": True, "retries": 2, "retry_delay": timedelta(minutes=5)},
    tags=["bionicpro", "reports"],
)
def bionicpro_reports() -> None:
    @task
    def load_telemetry() -> int:
        day = report_day()
        rows = PostgresHook(postgres_conn_id="telemetry_db").get_records(
            TELEMETRY_SQL,
            parameters={"start": day, "end": day + timedelta(days=1)},
        )
        client = clickhouse()
        client.command(f"ALTER TABLE telemetry_raw DROP PARTITION ID '{day:%Y%m%d}'")
        if rows:
            client.insert("telemetry_raw", rows, column_names=TELEMETRY_COLUMNS)
        return len(rows)

    @task
    def refresh_mart() -> None:
        """
        Rebuilds the mart before the day is marked processed.
        """

        client = clickhouse()
        client.command("SYSTEM REFRESH VIEW report_mart_mv")
        client.command("SYSTEM WAIT VIEW report_mart_mv")

    @task
    def mark_processed() -> None:
        clickhouse().command(
            "INSERT INTO etl_progress SELECT {day:Date}, now()",
            parameters={"day": report_day()},
        )

    load_telemetry() >> refresh_mart() >> mark_processed()


bionicpro_reports()
