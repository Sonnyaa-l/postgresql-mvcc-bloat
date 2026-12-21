-- Уточнение по запросу. Для диагностических замеров нужно расширение pgstattuple.
SELECT clock_timestamp() AS measured_at, t.table_len,
       t.dead_tuple_count, t.dead_tuple_len, t.approx_free_space, t.approx_free_percent
FROM pgstattuple_approx('lab.mvcc_rows'::regclass) AS t;

SELECT c.relname, s.leaf_pages, s.deleted_pages,
       s.avg_leaf_density, s.leaf_fragmentation
FROM pg_class AS c
CROSS JOIN LATERAL pgstatindex(c.oid::regclass) AS s
WHERE c.oid IN ('lab.mvcc_rows_pkey'::regclass, 'lab.mvcc_rows_score_idx'::regclass);
