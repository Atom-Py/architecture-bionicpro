-- Reports OLAP database. The bionicpro_reports DAG in Airflow fills the tables.

CREATE DATABASE IF NOT EXISTS reports;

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

-- Days the DAG has fully processed: reports cover only these days
CREATE TABLE IF NOT EXISTS reports.etl_progress
(
    processed_date Date,
    finished_at DateTime
)
ENGINE = ReplacingMergeTree(finished_at)
ORDER BY processed_date;
