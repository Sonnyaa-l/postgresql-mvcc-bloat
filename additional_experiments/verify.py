"""Повторяет один контрольный прогон и сохраняет два замера в CSV."""
import argparse
import csv
from pathlib import Path
from random import Random
from subprocess import run
from time import perf_counter

import psycopg
from psycopg import sql
from psycopg.conninfo import conninfo_to_dict
from psycopg.rows import dict_row

FOLDER = Path(__file__).resolve().parent
METHODS = {
    "vacuum": "VACUUM (INDEX_CLEANUP ON) lab.mvcc_rows",
    "vacuum_full": "VACUUM FULL lab.mvcc_rows",
    "reindex_score": "REINDEX INDEX lab.mvcc_rows_score_idx",
    "reindex_table": "REINDEX TABLE lab.mvcc_rows",
}


def apply_updates(conn, column):
    # Один и тот же seed даёт одинаковые наборы id в обоих сценариях.
    rng = Random(42)
    query = sql.SQL(
        "UPDATE lab.mvcc_rows SET {0} = {0} + 131072 WHERE id = ANY(%s::integer[])"
    ).format(sql.Identifier(column))
    for _ in range(10):
        ids = rng.sample(range(1, 100001), 20000)
        for start in range(0, 20000, 5000):
            with conn.transaction():
                conn.execute(query, (ids[start:start + 5000],))
                conn.execute("SELECT pg_stat_force_next_flush()")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dsn", required=True)
    parser.add_argument("--scenario", choices=["score", "counter"], required=True)
    parser.add_argument("--method", choices=[*METHODS, "pg_repack"], required=True)
    parser.add_argument("--container", default="mvcc-repack-db")
    args = parser.parse_args()
    if conninfo_to_dict(args.dsn).get("dbname") != "mvcc_course_extra":
        parser.error("Нужна отдельная тестовая база mvcc_course_extra.")

    setup = (FOLDER / "setup.sql").read_text(encoding="utf-8")
    measure = (FOLDER / "measure.sql").read_text(encoding="utf-8")
    output = Path(f"verify_{args.method}_{args.scenario}.csv")

    with psycopg.connect(args.dsn, autocommit=True, row_factory=dict_row) as conn:
        with output.open("x", encoding="utf-8-sig", newline="") as file:
            # Готовим чистую таблицу, обновляем строки и снимаем замер.
            conn.execute("CREATE SCHEMA IF NOT EXISTS lab")
            conn.execute("CREATE EXTENSION IF NOT EXISTS pgstattuple")
            conn.execute(setup, prepare=False)
            apply_updates(conn, args.scenario)
            before = conn.execute(measure).fetchone()
            if before["updates"] != 200000:
                raise RuntimeError("Ожидалось ровно 200 000 обновлений.")

            # Выполняем один выбранный вариант обслуживания.
            started = perf_counter()
            if args.method == "pg_repack":
                run(["docker", "exec", args.container, "pg_repack", "-U", "postgres",
                     "-d", "mvcc_course_extra", "-t", "lab.mvcc_rows", "--no-order",
                     "--jobs=1", "--wait-timeout=15", "--no-kill-backend"], check=True)
            else:
                conn.execute(METHODS[args.method])
            duration_ms = round((perf_counter() - started) * 1000, 2)
            after = conn.execute(measure).fetchone()
            if args.method == "pg_repack" and after["heap_filenode"] == before["heap_filenode"]:
                raise RuntimeError("pg_repack не переписал таблицу.")

            writer = csv.DictWriter(file, ["phase", "duration_ms", *before])
            writer.writeheader()
            writer.writerow({"phase": "before", "duration_ms": "", **before})
            writer.writerow({"phase": "after", "duration_ms": duration_ms, **after})

    print(f"Два замера сохранены в {output.resolve()}")


if __name__ == "__main__":
    main()
