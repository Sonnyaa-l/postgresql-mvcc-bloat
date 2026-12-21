"""Сохраняет периодические замеры состояния таблицы в CSV."""
import argparse
import csv
from pathlib import Path
from time import sleep

import psycopg
from psycopg.rows import dict_row

FOLDER = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dsn", required=True)
    parser.add_argument("--samples", type=int, default=3)
    parser.add_argument("--seconds", type=float, default=60)
    parser.add_argument("--output", type=Path, default=Path("monitoring.csv"))
    parser.add_argument("--compact-score-bytes", type=int,
                        help="Размер компактного индекса score на сопоставимых данных.")
    parser.add_argument("--alert-ratio", type=float, default=1.20)
    args = parser.parse_args()
    if args.samples < 1 or args.seconds < 0:
        parser.error("Нужен хотя бы один замер и неотрицательный интервал.")
    if (args.compact_score_bytes is not None and args.compact_score_bytes <= 0
            or not args.alert_ratio > 1):
        parser.error("Размер компактного индекса должен быть положительным, а порог — больше 1.")
    query = (FOLDER / "monitoring.sql").read_text(encoding="utf-8")
    with psycopg.connect(args.dsn, autocommit=True, row_factory=dict_row) as conn:
        with args.output.open("x", encoding="utf-8-sig", newline="") as file:
            writer = None
            previous = None
            consecutive = 0
            for sample in range(args.samples):
                row = conn.execute(query).fetchone()
                if row is None:
                    raise RuntimeError("Таблица lab.mvcc_rows отсутствует.")
                total = row["updates"]
                hot = row["hot_updates"]
                same_table = previous and previous["relation_oid"] == row["relation_oid"]
                updates_delta = total - previous["updates"] if same_table else None
                hot_delta = hot - previous["hot_updates"] if same_table else None
                row["hot_percent_since_previous"] = (
                    round(100 * hot_delta / updates_delta, 2)
                    if updates_delta and 0 <= hot_delta <= updates_delta
                    else None
                )
                reference = args.compact_score_bytes
                ratio = row["score_main_bytes"] / reference if reference else None
                if not same_table:
                    consecutive = 0
                consecutive = consecutive + 1 if ratio and ratio >= args.alert_ratio else 0
                row["score_size_to_compact"] = round(ratio, 4) if ratio else None
                row["review_score_index"] = consecutive >= 3
                if writer is None:
                    writer = csv.DictWriter(file, fieldnames=list(row))
                    writer.writeheader()
                writer.writerow(row)
                file.flush()
                previous = row
                if sample + 1 < args.samples:
                    sleep(args.seconds)


if __name__ == "__main__":
    main()
