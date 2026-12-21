# Короткая версия для демонстрации

- `monitor.py` выполняет `monitoring.sql` через заданный интервал и сохраняет CSV. Команды запуска такие же, как при первом тесте. `diagnostics.sql` можно отдельно открыть в pgAdmin.
- `verify.py` выполняет один контрольный прогон. `setup.sql` содержит подготовку таблицы, а `measure.sql` — запрос замера размеров таблицы, двух индексов и их служебных файлов.

## Один контрольный прогон

Если контейнер `mvcc-repack-db` уже запущен, создайте отдельную базу:

```powershell
docker exec mvcc-repack-db createdb -U postgres mvcc_course_extra
docker exec mvcc-repack-db psql -U postgres -d mvcc_course_extra -c "CREATE EXTENSION IF NOT EXISTS pg_repack"
```

Вторая команда нужна только для варианта `pg_repack`. Контейнер уже должен содержать эту утилиту. Подготовка нового контейнера описана в полной версии дополнений.

Затем в PowerShell в папке короткой версии выполните:

```powershell
$env:PGPASSWORD = [System.Net.NetworkCredential]::new("", (Read-Host "Пароль PostgreSQL" -AsSecureString)).Password
python verify.py --dsn "host=localhost port=5434 dbname=mvcc_course_extra user=postgres" --scenario score --method reindex_table
Remove-Item Env:PGPASSWORD
```

Пример рассчитан на прежний контейнер на порту 5434. Скрипт пересоздаёт `lab.mvcc_rows` в отдельной базе. Результат появится в текущей папке в `verify_reindex_table_score.csv`. Для повторного запуска того же сочетания переименуйте первый CSV, чтобы сохранить оба результата.

## Результаты для отчёта

`results/control_measurements.csv` содержит по одной паре замеров для каждого сочетания сценария и варианта обслуживания. `results/monitoring_example.csv` показывает срабатывание сигнала в демонстрации. Данные контрольной серии получены на отдельном стенде PostgreSQL 18.7. Длительности сравниваются как ориентировочные, а в pg_repack включён запуск Docker.
