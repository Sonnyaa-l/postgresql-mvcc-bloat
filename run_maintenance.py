# Подключаем модули для SQL, CSV, запуска pg_repack и замера времени
import csv
from getpass import getpass
from random import Random
from subprocess import run
from time import perf_counter

import psycopg

# Выбираем метод для текущего прогона

method = "pg_repack"
output_file = f"maintenance_{method.lower().replace(' ', '_')}_counter.csv"

sql_commands = {
    "VACUUM": "VACUUM (INDEX_CLEANUP ON) lab.mvcc_rows;",
    "VACUUM FULL": "VACUUM FULL lab.mvcc_rows;",
    "REINDEX": "REINDEX INDEX lab.mvcc_rows_score_idx;",
}

# Читаем команды для создания свежей таблицы
with open("setup.sql", encoding="utf-8") as file:
    setup_sql = file.read()

# Запрос для замера состояния таблицы и индекса
measure_sql = """
    SELECT pg_relation_size('lab.mvcc_rows'),
           pg_relation_size('lab.mvcc_rows_score_idx'),
           pg_total_relation_size('lab.mvcc_rows'),
           dead_tuple_count,
           free_percent,
           avg_leaf_density,
           leaf_fragmentation
    FROM pgstattuple('lab.mvcc_rows')
    CROSS JOIN pgstatindex('lab.mvcc_rows_score_idx');
"""

# Обновляем столбец без индекса у строк из текущей партии
update_sql = """
    UPDATE lab.mvcc_rows
    SET counter = counter + 131072
    WHERE id = ANY(%s::integer[]);
"""

random_generator = Random(42)
total_updates = 0

with psycopg.connect(
    host="127.0.0.1",
    port=5434,
    dbname="mvcc_compare",
    user="postgres",
    password=getpass("Пароль PostgreSQL в Docker: "),
    connect_timeout=5,
) as connection:
    # Создаём таблицу и повторяем те же 10 раундов по четыре партии
    connection.execute(setup_sql, prepare=False)
    connection.commit()

    for round_no in range(1, 11):
        row_ids = random_generator.sample(range(1, 100001), 20000)

        for start in range(0, 20000, 5000):
            batch_ids = row_ids[start:start + 5000]
            update = connection.execute(update_sql, (batch_ids,))
            total_updates += update.rowcount
            connection.commit()

    # Снимаем замер до обслуживания
    before = connection.execute(measure_sql).fetchone()
    connection.commit()
    connection.autocommit = True

    # Выполняем выбранный метод и замеряем его время
    if method == "pg_repack":
        file_before = connection.execute(
            "SELECT pg_relation_filenode('lab.mvcc_rows');"
        ).fetchone()[0]

        started_at = perf_counter()
        run([
            "docker", "exec", "mvcc-repack-db", "pg_repack",
            "--dbname=mvcc_compare", "--username=postgres",
            "--table=lab.mvcc_rows", "--no-order",
            "--jobs=1", "--wait-timeout=15", "--no-kill-backend"
        ], check=True)
        duration_ms = round((perf_counter() - started_at) * 1000, 2)

        file_after = connection.execute(
            "SELECT pg_relation_filenode('lab.mvcc_rows');"
        ).fetchone()[0]
        if file_after == file_before:
            raise RuntimeError("pg_repack не переписал таблицу.")
    else:
        started_at = perf_counter()
        connection.execute(sql_commands[method])
        duration_ms = round((perf_counter() - started_at) * 1000, 2)

    # Снимаем замер после обслуживания
    after = connection.execute(measure_sql).fetchone()

# Записываем две строки замеров в CSV
with open(output_file, "w", newline="", encoding="utf-8-sig") as file:
    writer = csv.writer(file)
    writer.writerow([
        "Этап", "Размер таблицы (байт)", "Размер индекса score (байт)",
        "Размер таблицы со всеми индексами (байт)", "Мёртвые версии строк",
        "Свободное место (%)", "Заполненность листовых страниц (%)",
        "Фрагментация индекса (%)", "Время операции (мс)"
    ])
    writer.writerow([f"До {method}", *before, ""])
    writer.writerow([f"После {method}", *after, duration_ms])

print("Всего обновлений строк:", total_updates)
print("Замеры сохранены в", output_file)