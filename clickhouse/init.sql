-- Reports OLAP database. The bionicpro_reports DAG in Airflow fills the tables.

CREATE DATABASE IF NOT EXISTS reports;

-- Snapshot of CRM customers and their prostheses, rewritten by every DAG run
CREATE TABLE IF NOT EXISTS reports.crm_customers
(
    username String,
    full_name String,
    email String,
    country String,
    prosthesis_id UInt32,
    model String,
    serial_number String
)
ENGINE = MergeTree
ORDER BY prosthesis_id;

-- Raw telemetry, one partition a day: reloading a day replaces its partition
CREATE TABLE IF NOT EXISTS reports.telemetry_raw
(
    prosthesis_id UInt32,
    recorded_at DateTime,
    movement LowCardinality(String),
    reaction_ms UInt32,
    battery_pct UInt8,
    error_code UInt8
)
ENGINE = MergeTree
PARTITION BY toDate(recorded_at)
ORDER BY (prosthesis_id, recorded_at);

-- Reports data mart: one row per user, prosthesis and day. The rows of a user
-- are adjacent in the primary key, reloading a day replaces rows by key
-- (read with FINAL)
CREATE TABLE IF NOT EXISTS reports.user_reports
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
    loaded_at DateTime
)
ENGINE = ReplacingMergeTree(loaded_at)
PARTITION BY toYYYYMM(report_date)
ORDER BY (username, prosthesis_id, report_date);

-- Days the DAG has fully processed: reports cover only these days
CREATE TABLE IF NOT EXISTS reports.etl_progress
(
    processed_date Date,
    finished_at DateTime
)
ENGINE = ReplacingMergeTree(finished_at)
ORDER BY processed_date;
