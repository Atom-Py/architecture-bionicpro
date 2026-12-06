-- CRM tables from Debezium. Kafka engine tables read the change topics,
-- materialized views move the changes into ReplacingMergeTree tables: a change
-- replaces the row by id when its LSN is greater, a deleted row is hidden
-- (read with FINAL).

CREATE TABLE IF NOT EXISTS reports.crm_customers_queue
(
    id UInt32,
    username String,
    full_name String,
    email String,
    country String,
    __deleted String,
    __lsn UInt64
)
ENGINE = Kafka
SETTINGS
    kafka_broker_list = 'kafka:9092',
    kafka_topic_list = 'crm.public.customers',
    kafka_group_name = 'clickhouse_crm_customers',
    kafka_format = 'JSONEachRow';

CREATE TABLE IF NOT EXISTS reports.crm_customers
(
    id UInt32,
    username String,
    full_name String,
    email String,
    country String,
    version UInt64,
    is_deleted UInt8
)
ENGINE = ReplacingMergeTree(version, is_deleted)
ORDER BY id;

CREATE MATERIALIZED VIEW IF NOT EXISTS reports.crm_customers_mv TO reports.crm_customers AS
SELECT
    id,
    username,
    full_name,
    email,
    country,
    __lsn AS version,
    __deleted = 'true' AS is_deleted
FROM reports.crm_customers_queue;

CREATE TABLE IF NOT EXISTS reports.crm_prostheses_queue
(
    id UInt32,
    customer_id UInt32,
    model String,
    serial_number String,
    -- Debezium sends a DATE as days since 1970-01-01
    installed_at Int32,
    __deleted String,
    __lsn UInt64
)
ENGINE = Kafka
SETTINGS
    kafka_broker_list = 'kafka:9092',
    kafka_topic_list = 'crm.public.prostheses',
    kafka_group_name = 'clickhouse_crm_prostheses',
    kafka_format = 'JSONEachRow';

CREATE TABLE IF NOT EXISTS reports.crm_prostheses
(
    id UInt32,
    customer_id UInt32,
    model String,
    serial_number String,
    installed_at Date,
    version UInt64,
    is_deleted UInt8
)
ENGINE = ReplacingMergeTree(version, is_deleted)
ORDER BY id;

CREATE MATERIALIZED VIEW IF NOT EXISTS reports.crm_prostheses_mv TO reports.crm_prostheses AS
SELECT
    id,
    customer_id,
    model,
    serial_number,
    toDate('1970-01-01') + installed_at AS installed_at,
    __lsn AS version,
    __deleted = 'true' AS is_deleted
FROM reports.crm_prostheses_queue;
