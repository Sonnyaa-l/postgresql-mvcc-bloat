# Подключаем модули для работы с PostgreSQL и CSV
import csv
from getpass import getpass

import psycopg

# Получаем один замер таблицы и индекса
with psycopg.connect(
    host="localhost",
    port=5433,
    dbname="mvcc_lab",
    user="mvcc_student",
    password=getpass("Пароль PostgreSQL: "),
) as connection:
    result = connection.execute("""
        SELECT pg_relation_size('mvcc_rows_a') AS table_bytes,
               pg_relation_size('mvcc_rows_a_score_idx') AS index_bytes,
               dead_tuple_count,
               free_percent,
               avg_leaf_density,
               leaf_fragmentation
        FROM pgstattuple('mvcc_rows_a')
        CROSS JOIN pgstatindex('mvcc_rows_a_score_idx');
    """)
    row = result.fetchone()

# Записываем заголовки и одну строку с результатом
with open("pilot_measurement.csv", "w", newline="", encoding="utf-8") as file:
    writer = csv.writer(file)
    writer.writerow([
        "table_bytes", "index_bytes", "dead_tuple_count",
        "free_percent", "avg_leaf_density", "leaf_fragmentation"
    ])
    writer.writerow(row)