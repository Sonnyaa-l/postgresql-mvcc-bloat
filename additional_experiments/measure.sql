SELECT pg_relation_size('lab.mvcc_rows', 'main') AS heap_main,
       pg_relation_size('lab.mvcc_rows', 'fsm') AS heap_fsm,
       pg_relation_size('lab.mvcc_rows', 'vm') AS heap_vm,
       pg_relation_size('lab.mvcc_rows_pkey', 'main') AS pk_main,
       pg_relation_size('lab.mvcc_rows_pkey', 'fsm') AS pk_fsm,
       pg_relation_size('lab.mvcc_rows_score_idx', 'main') AS score_main,
       pg_relation_size('lab.mvcc_rows_score_idx', 'fsm') AS score_fsm,
       pg_total_relation_size('lab.mvcc_rows') AS total,
       dead_tuple_count AS dead, free_percent,
       leaf_pages, deleted_pages, avg_leaf_density, leaf_fragmentation,
       n_tup_upd AS updates, n_tup_hot_upd AS hot,
       pg_relation_filenode('lab.mvcc_rows') AS heap_filenode
FROM pgstattuple('lab.mvcc_rows')
CROSS JOIN pgstatindex('lab.mvcc_rows_score_idx')
CROSS JOIN pg_stat_user_tables
WHERE relid = 'lab.mvcc_rows'::regclass;
