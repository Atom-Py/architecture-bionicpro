"""
Daily ETL for BionicPRO reports into ClickHouse.

A run at 01:00 processes the previous day: customers and prostheses
from the CRM DB, the telemetry of the day from the telemetry DB, then
the aggregates of the day into the user_reports data mart and the day
into etl_progress.
"""

from datetime import date, timedelta

from airflow.providers.postgres.hooks.postgres import PostgresHook
from airflow.sdk import BaseHook, dag, get_current_context, task
from clickhouse_connect import get_client
from clickhouse_connect.driver.client import Client
from pendulum import datetime

CRM_SQL = """
    SELECT c.username, c.full_name, c.email, c.country, p.id, p.model, p.serial_number
    FROM customers AS c
    JOIN prostheses AS p ON p.customer_id = c.id
"""

TELEMETRY_SQL = """
    SELECT prosthesis_id, recorded_at, movement, reaction_ms, battery_pct, error_code
    FROM telemetry
    WHERE recorded_at >= %(start)s AND recorded_at < %(end)s
"""

MART_SQL = """
    INSERT INTO user_reports
    SELECT
        c.username,
        t.prosthesis_id,
        c.model,
        c.serial_number,
        c.full_name,
        c.country,
        toDate(t.recorded_at) AS report_date,
        count() AS movements,
        avg(t.reaction_ms) AS avg_reaction_ms,
        max(t.reaction_ms) AS max_reaction_ms,
        countIf(t.error_code != 0) AS errors,
        avg(t.battery_pct) AS avg_battery_pct,
        now() AS loaded_at
    FROM telemetry_raw AS t
    INNER JOIN crm_customers AS c ON c.prosthesis_id = t.prosthesis_id
    WHERE toDate(t.recorded_at) = {day:Date}
    GROUP BY
        c.username, t.prosthesis_id, c.model, c.serial_number, c.full_name, c.country, report_date
"""

CRM_COLUMNS = [
    "username",
    "full_name",
    "email",
    "country",
    "prosthesis_id",
    "model",
    "serial_number",
]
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
    def load_crm() -> int:
        rows = PostgresHook(postgres_conn_id="crm_db").get_records(CRM_SQL)
        client = clickhouse()
        client.command("TRUNCATE TABLE crm_customers")
        client.insert("crm_customers", rows, column_names=CRM_COLUMNS)
        return len(rows)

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
    def build_mart() -> None:
        clickhouse().command(MART_SQL, parameters={"day": report_day()})

    @task
    def mark_processed() -> None:
        clickhouse().command(
            "INSERT INTO etl_progress SELECT {day:Date}, now()",
            parameters={"day": report_day()},
        )

    load_crm() >> load_telemetry() >> build_mart() >> mark_processed()


bionicpro_reports()
