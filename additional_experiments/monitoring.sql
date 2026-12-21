-- Регулярный замер. Сохраняйте результат с датой, например как строку CSV.
SELECT clock_timestamp() AS measured_at,
       s.relid::bigint AS relation_oid,
       pg_relation_size(s.relid) AS table_main_bytes,
       pg_relation_size('lab.mvcc_rows_pkey') AS pk_main_bytes,
       pg_relation_size('lab.mvcc_rows_score_idx') AS score_main_bytes,
       pg_total_relation_size(s.relid) AS total_bytes,
       s.n_live_tup AS estimated_live,
       s.n_dead_tup AS estimated_dead,
       s.n_tup_upd AS updates,
       s.n_tup_hot_upd AS hot_updates,
       s.last_vacuum,
       s.last_autovacuum
FROM pg_stat_user_tables AS s
WHERE s.schemaname = 'lab' AND s.relname = 'mvcc_rows';

