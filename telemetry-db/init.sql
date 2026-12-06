-- Prosthesis telemetry: events the chip sends through the API.

CREATE TABLE telemetry (
    id BIGSERIAL PRIMARY KEY,
    prosthesis_id INTEGER NOT NULL,
    recorded_at TIMESTAMP NOT NULL,
    movement VARCHAR(50) NOT NULL,
    reaction_ms INTEGER NOT NULL,
    battery_pct SMALLINT NOT NULL,
    error_code SMALLINT NOT NULL DEFAULT 0
);

CREATE INDEX telemetry_recorded_at_idx ON telemetry (recorded_at);

-- Test events from 2026-11-23 to 2026-12-05: 200 a day for each prosthesis
-- from the CRM (id 1-6), the seed makes the values repeatable
SELECT setseed(0.42);

INSERT INTO telemetry (prosthesis_id, recorded_at, movement, reaction_ms, battery_pct, error_code)
SELECT
  p.id,
  d.day + make_interval(secs => floor(random() * 86400)::int),
  (ARRAY['grip', 'release', 'pinch', 'rotate', 'step'])[1 + floor(random() * 5)::int],
  40 + floor(random() * 90)::int,
  20 + floor(random() * 80)::int,
  CASE WHEN random() < 0.03 THEN 1 + floor(random() * 3)::int ELSE 0 END
FROM generate_series(1, 6) AS p (id)
CROSS JOIN generate_series('2026-11-23'::timestamp, '2026-12-05'::timestamp, interval '1 day') AS d (day)
CROSS JOIN generate_series(1, 200) AS n (i);
