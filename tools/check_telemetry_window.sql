-- Run with psql -X -v ON_ERROR_STOP=1 and set machine, from_utc, to_utc, min_samples.
-- Choose a window with a single continuously running gateway process.
WITH sample AS (
    SELECT ts, seq,
           array_agg(DISTINCT metric ORDER BY metric) AS metrics,
           count(*) - count(DISTINCT metric) AS duplicate_rows
    FROM telemetry
    WHERE machine_id = :'machine'
      AND ts >= :'from_utc'::timestamptz AND ts < :'to_utc'::timestamptz
    GROUP BY ts, seq
), ordered AS (
    SELECT *, lag(seq) OVER (ORDER BY ts, seq) AS previous_seq
    FROM sample
), summary AS (
    SELECT count(*) AS samples,
           min(ts) AS first_ts, max(ts) AS last_ts,
           count(*) FILTER (WHERE seq IS NULL OR seq < 1
               OR (previous_seq IS NOT NULL AND seq <= previous_seq)) AS bad_sequences,
           coalesce(sum(greatest(seq - previous_seq - 1, 0)), 0) AS missing_sequences,
           count(*) FILTER (WHERE metrics <> ARRAY[
               'fault_code', 'mode', 'motor_current_a', 'motor_running',
               'motor_speed_rpm', 'part_count', 'spindle_temp_c'
           ]::text[]) AS incomplete_samples,
           coalesce(sum(duplicate_rows), 0) AS duplicate_rows
    FROM ordered
)
SELECT row_to_json(summary) AS window_summary,
       (samples >= :'min_samples'::integer AND bad_sequences = 0
           AND missing_sequences = 0 AND incomplete_samples = 0) AS window_ok
FROM summary
\gset
\echo :window_summary
\if :window_ok
\else
DO $$ BEGIN RAISE EXCEPTION 'Telemetry acceptance window failed'; END $$;
\endif
