from pathlib import Path

import pandas as pd
import streamlit as st
import altair as alt


folder = Path(__file__).resolve().parent
mib = 1024 ** 2

round_column = "Раунд"
table_size = "Размер таблицы (байт)"
index_size = "Размер индекса (байт)"
fragmentation = "Фрагментация индекса (%)"
update_count = "Всего обновлений строк"
hot_count = "Из них HOT"
total_size = "Размер таблицы со всеми индексами (байт)"

methods = {
    "VACUUM": "vacuum",
    "VACUUM FULL": "vacuum_full",
    "REINDEX": "reindex",
    "pg_repack": "pg_repack",
}


# Читаем CSV рядом и проверяем столбцы для расчётов.
def read_csv(filename, required_columns, numeric_columns):
    try:
        data = pd.read_csv(folder / filename, encoding="utf-8-sig")
    except FileNotFoundError:
        st.error(f"Файл {filename} не найден. Положи его в папку {folder}.")
        return None
    except (OSError, UnicodeError, pd.errors.ParserError, pd.errors.EmptyDataError):
        st.error(f"Не удалось прочитать {filename}. Проверь, что это CSV из скрипта.")
        return None

    missing = [column for column in required_columns if column not in data.columns]
    if missing:
        st.error(f"В файле {filename} отсутствуют столбцы: {', '.join(missing)}.")
        return None
    if data.empty:
        st.error(f"В файле {filename} нет строк с замерами.")
        return None

    for column in numeric_columns:
        data[column] = pd.to_numeric(data[column], errors="coerce")
        if data[column].isna().any():
            st.error(f"В файле {filename} в столбце «{column}» должны быть числа.")
            return None

    return data


# Вычитаем накопительные счётчики предыдущего раунда.
def hot_share(data):
    updates = data[update_count].diff()
    hot_updates = data[hot_count].diff()
    return hot_updates / updates.where(updates > 0) * 100


def show_chart(title, score_values, counter_values):
    chart_data = pd.DataFrame({
        "Обновляли score": score_values,
        "Обновляли counter": counter_values,
    }).dropna(how="all")
    st.subheader(title)
    st.line_chart(chart_data, x_label="Раунд")


def show_rounds():
    columns = [round_column, table_size, index_size, fragmentation, update_count, hot_count]
    score = read_csv("rounds_score.csv", columns, columns)
    counter = read_csv("rounds_counter.csv", columns, columns)
    if score is None or counter is None:
        return

    if score[round_column].duplicated().any() or counter[round_column].duplicated().any():
        st.error("Проверь CSV с раундами. Для каждого раунда должен быть один замер.")
        return

    # Номер раунда становится осью X. Исходные столбцы CSV сохраняются.
    score_rounds = score.set_index(round_column).sort_index()
    counter_rounds = counter.set_index(round_column).sort_index()

    left, right = st.columns(2)
    with left:
        show_chart("Размер индекса, МиБ", score_rounds[index_size] / mib,
                   counter_rounds[index_size] / mib)
        show_chart("Фрагментация индекса, %", score_rounds[fragmentation],
                   counter_rounds[fragmentation])
    with right:
        show_chart("Размер таблицы, МиБ", score_rounds[table_size] / mib,
                   counter_rounds[table_size] / mib)
        show_chart("Доля HOT за раунд, %", hot_share(score_rounds), hot_share(counter_rounds))

    with st.expander("Исходные замеры"):
        st.write("Обновляли score")
        st.dataframe(score.sort_values(round_column), hide_index=True)
        st.write("Обновляли counter")
        st.dataframe(counter.sort_values(round_column), hide_index=True)


def show_maintenance():
    scenario = st.selectbox("Какой столбец обновляли?", ["score", "counter"])
    selected_method = st.selectbox("Метод обслуживания", list(methods))
    columns = ["Этап", total_size, "Свободное место (%)", "Время операции (мс)"]
    freed_by_method = {}

    # Собираем результаты четырёх методов для выбранного сценария.
    for method, file_part in methods.items():
        filename = f"maintenance_{file_part}_{scenario}.csv"
        data = read_csv(filename, columns, [total_size])
        if data is None:
            continue
        if len(data) != 2:
            st.error(f"В файле {filename} должны быть две строки: до и после обслуживания.")
            continue

        before, after = data[total_size]
        freed = int(before - after)
        freed_by_method[method] = freed

        if method == selected_method:
            st.dataframe(data, hide_index=True)
            st.metric("Освобождено на диске, байт", freed)

    if freed_by_method:
        comparison = pd.DataFrame({
            "Метод": list(freed_by_method),
            "Освобождено, байт": list(freed_by_method.values()),
        })
        st.subheader("Сколько места освободил каждый метод")
        st.bar_chart(comparison, x="Метод", y="Освобождено, байт")
        st.caption("Отрицательное значение означает, что общий размер вырос.")

    st.caption("Время pg_repack включает запуск через docker exec.")

def show_monitoring():
    # Читаем сохранённые результаты запуска мониторинга
    ratio_col = "score_size_to_compact"
    signal_col = "review_score_index"
    data = read_csv(
        "additional_experiments/results/monitoring_example.csv",
        [ratio_col, signal_col],
        [ratio_col],
    )
    if data is None:
        return

    data = data.rename(columns={ratio_col: "Отношение размера"})
    data["Замер"] = range(1, len(data) + 1)
    data["Порог"] = 1.20
    data["Сигнал"] = data[signal_col].astype(str).str.strip().str.lower().eq("true")

    # Рисуем отношение размеров и линию порога
    st.caption("Показаны замеры из сохранённого CSV мониторинга.")
    x_axis = alt.X("Замер:O", title="Номер замера")
    lines = alt.Chart(data).transform_fold(
        ["Отношение размера", "Порог"], as_=["Показатель", "Значение"]
    ).mark_line(point=True).encode(
        x=x_axis,
        y=alt.Y("Значение:Q", title="Отношение размеров", scale=alt.Scale(zero=False)),
        color="Показатель:N",
        tooltip=["Замер:O", "Показатель:N", "Значение:Q"],
    )

    # Отмечаем первый замер, на котором появился сигнал
    first_signal = data.loc[data["Сигнал"]].head(1)
    marker = alt.Chart(first_signal).mark_circle(color="red", size=120).encode(
        x=x_axis,
        y=alt.Y("Отношение размера:Q"),
    )
    st.altair_chart(lines + marker)

    if data["Сигнал"].iloc[-1]:
        st.warning("Последний замер: проверить индекс.")
    else:
        st.success("Последний замер: сигнал отсутствует.")

st.set_page_config(page_title="Эксперименты PostgreSQL", layout="wide")
st.title("Разрастание таблиц и фрагментация индексов")

rounds_tab, maintenance_tab, monitoring_tab = st.tabs(
    ["Обновления", "Обслуживание", "Мониторинг"]
)

with rounds_tab:
    show_rounds()

with maintenance_tab:
    show_maintenance()

with monitoring_tab:
    show_monitoring()
