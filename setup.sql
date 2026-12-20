-- Убираем таблицу предыдущего прогона из схемы lab
DROP TABLE IF EXISTS lab.mvcc_rows;

-- Создаём таблицу с запасом места на страницах
CREATE TABLE lab.mvcc_rows (
    id INTEGER PRIMARY KEY,
    score INTEGER NOT NULL,
    counter INTEGER NOT NULL
) WITH (fillfactor = 80);

-- Выбираем момент очистки вручную
ALTER TABLE lab.mvcc_rows SET (autovacuum_enabled = false);

-- Заполняем таблицу 100 000 тестовых строк
INSERT INTO lab.mvcc_rows (id, score, counter)
SELECT n, n, 0
FROM generate_series(1, 100000) AS g(n);

-- Создаём индекс по столбцу score
CREATE INDEX mvcc_rows_score_idx ON lab.mvcc_rows (score);