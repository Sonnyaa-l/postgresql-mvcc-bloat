# Подключаем модули для работы с PostgreSQL и CSV
import csv
from getpass import getpass
from random import Random

import psycopg

# Читаем команды для подготовки таблицы
with open("setup.sql", encoding="utf-8") as file:
    setup_sql = file.read()

# Запрос для одного замера
measure_sql = """
    SELECT CAST(%s AS text) AS phase,
           CAST(%s AS integer) AS round_no,
           pg_relation_size('lab.mvcc_rows') AS table_bytes,
           pg_relation_size('lab.mvcc_rows_score_idx') AS index_bytes,
           dead_tuple_count,
           free_percent,
           avg_leaf_density,
           leaf_fragmentation,
           stats.n_tup_upd,
           stats.n_tup_hot_upd
    FROM pgstattuple('lab.mvcc_rows')
    CROSS JOIN pgstatindex('lab.mvcc_rows_score_idx')
    CROSS JOIN pg_stat_user_tables AS stats
    WHERE stats.schemaname = 'lab' AND stats.relname = 'mvcc_rows';
"""

# Обновляем score у строк из переданного списка id
update_sql = """
    UPDATE lab.mvcc_rows
    SET counter = counter + 131072.
    WHERE id = ANY(%s::integer[]);
"""

# Фиксируем начальное значение генератора для повторяемости опыта
random_generator = Random(42)
measurements = []
total_updates = 0

with psycopg.connect(
    host="localhost",
    port=5433,
    dbname="mvcc_lab",
    user="mvcc_student",
    password=getpass("Пароль PostgreSQL: "),
) as connection:
    # Создаём таблицу и снимаем замер на раунде 0
    connection.execute(setup_sql, prepare=False)
    connection.commit()
    baseline = connection.execute(measure_sql, ("baseline", 0)).fetchone()
    measurements.append(baseline)

    # В каждом раунде выбираем 20 000 разных строк
    for round_no in range(1, 11):
        row_ids = random_generator.sample(range(1, 100001), 20000)

        # Берём по 5 000 id, обновляем строки и сохраняем каждую партию
        for start in range(0, 20000, 5000):
            batch_ids = row_ids[start:start + 5000]
            update = connection.execute(update_sql, (batch_ids,))
            total_updates += update.rowcount
            connection.execute("SELECT pg_stat_force_next_flush();")
            connection.commit()

        # Снимаем один замер после всего раунда
        row = connection.execute(measure_sql, ("after_update", round_no)).fetchone()
        measurements.append(row)
        print("Раунд", round_no, "завершён")

# Сохраняем исходный замер и результаты всех раундов
# Сохраняем замеры в CSV с русскими заголовками
with open("rounds_counter.csv", "w", newline="", encoding="utf-8-sig") as file:
    writer = csv.writer(file)
    writer.writerow([
        "Этап",
        "Раунд",
        "Размер таблицы (байт)",
        "Размер индекса (байт)",
        "Мёртвые версии строк",
        "Свободное место (%)",
        "Заполненность листовых страниц (%)",
        "Фрагментация индекса (%)",
        "Всего обновлений строк",
        "Из них HOT"
    ])
    writer.writerows(measurements)
print("Всего обновлений строк:", total_updates)
print("Замеры сохранены в rounds_counter.csv")