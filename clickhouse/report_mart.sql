-- Reports data mart: telemetry by day joined with the CRM tables from CDC, one
-- row per user, prosthesis and day. The view rebuilds the mart every minute,
-- so CRM changes reach the reports without a DAG run; the DAG refreshes it
-- after loading a day.

CREATE TABLE IF NOT EXISTS reports.report_mart
(
    username String,
    prosthesis_id UInt32,
    model String,
    serial_number String,
    full_name String,
    country String,
    report_date Date,
    movements UInt32,
    avg_reaction_ms Float64,
    max_reaction_ms UInt32,
    errors UInt32,
    avg_battery_pct Float64,
    -- greatest LSN of the CRM rows of the report row
    crm_version UInt64
)
ENGINE = MergeTree
ORDER BY (username, prosthesis_id, report_date);

CREATE MATERIALIZED VIEW IF NOT EXISTS reports.report_mart_mv
REFRESH EVERY 1 MINUTE
TO reports.report_mart
AS
SELECT
    c.username AS username,
    t.prosthesis_id AS prosthesis_id,
    p.model AS model,
    p.serial_number AS serial_number,
    c.full_name AS full_name,
    c.country AS country,
    toDate(t.recorded_at) AS report_date,
    count() AS movements,
    avg(t.reaction_ms) AS avg_reaction_ms,
    max(t.reaction_ms) AS max_reaction_ms,
    countIf(t.error_code != 0) AS errors,
    avg(t.battery_pct) AS avg_battery_pct,
    greatest(max(c.version), max(p.version)) AS crm_version
FROM reports.telemetry_raw AS t
INNER JOIN
(
    SELECT id, customer_id, model, serial_number, version
    FROM reports.crm_prostheses FINAL
) AS p ON p.id = t.prosthesis_id
INNER JOIN
(
    SELECT id, username, full_name, country, version
    FROM reports.crm_customers FINAL
) AS c ON c.id = p.customer_id
GROUP BY
    c.username, t.prosthesis_id, p.model, p.serial_number, c.full_name, c.country, report_date;
