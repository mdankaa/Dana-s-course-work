
from pathlib import Path
import re
import pandas as pd


# ============================================================
# 1. ПУТИ К ФАЙЛАМ
# ============================================================

DESKTOP = Path.home() / "Desktop"

INPUT_FILE = DESKTOP / "word_analyses.xlsx"
DICTIONARY_FILE = DESKTOP / "dictionary.csv"
OUTPUT_FILE = DESKTOP / "morpheme_examples_result_2.xlsx"

PREFIX_FILES = [
    DESKTOP / "приставки" / "Префиксы.xlsx",
    DESKTOP / "приставки" / "nouns_with_prefixes.xlsx",
]

SUFFIX_FILES = [
    DESKTOP / "суффиксы" / "suffixes_nouns.xlsx",
    DESKTOP / "суффиксы" / "suffix_sequences_nouns.xlsx",
]


# ============================================================
# 2. НОРМАЛИЗАЦИЯ И ПОИСК СТОЛБЦОВ
# ============================================================

def clean_name(value):
    return re.sub(r"[\s_\-]+", " ", str(value).strip().lower())


def normalize(value):
    if pd.isna(value):
        return ""

    value = str(value).strip().lower().replace("ё", "е")
    return "".join(re.findall(r"[а-яa-z]", value))


def find_column(df, accepted_names):
    for col in df.columns:
        if clean_name(col) in accepted_names:
            return col
    return None


def find_morpheme_column(df, kind):

    keywords = (
        ("пристав", "префикс")
        if kind == "Приставки"
        else ("суффикс",)
    )

    for col in df.columns:
        name = clean_name(col)

        if any(word in name for word in keywords) and "последовательность" in name:
            return col

    for col in df.columns:
        name = clean_name(col)

        if any(word in name for word in keywords):
            return col

    raise ValueError(
        f"Не найден столбец с морфемами ({kind}). "
        f"Столбцы: {list(df.columns)}"
    )


# ============================================================
# 3. ЧТЕНИЕ DICTIONARY.CSV
# ============================================================

def read_dictionary():

    if not DICTIONARY_FILE.exists():
        raise FileNotFoundError(
            f"Не найден файл: {DICTIONARY_FILE}"
        )

    try:
        df = pd.read_csv(
            DICTIONARY_FILE,
            sep=";",
            encoding="cp1251"
        )
    except UnicodeDecodeError:
        df = pd.read_csv(
            DICTIONARY_FILE,
            sep=";",
            encoding="utf-8-sig"
        )

    cols = {
        name: find_column(df, {name})
        for name in (
            "lemma",
            "morph",
            "status",
            "place",
            "allomorph",
            "pos"
        )
    }

    missing = [
        name
        for name in ("lemma", "morph", "status", "place")
        if cols[name] is None
    ]

    if missing:
        raise ValueError(
            f"В dictionary.csv не найдены столбцы {missing}. "
            f"Фактические столбцы: {list(df.columns)}"
        )

    return df, cols


# ============================================================
# 4. СОЗДАНИЕ СЛОВАРЯ РАЗБОРОВ СЛОВ-ПРИМЕРОВ
# ============================================================

def build_example_analyses(df, cols):

    work = df.dropna(
        subset=[cols["lemma"], cols["morph"]]
    ).copy()

    if cols["pos"] is not None:

        work = work[
            work[cols["pos"]]
            .astype(str)
            .str.upper()
            .str.split(r"[,;\s]+")
            .apply(lambda parts: "S" in parts)
        ].copy()

    work["_key"] = work[cols["lemma"]].apply(normalize)

    work["_place_num"] = pd.to_numeric(
        work[cols["place"]],
        errors="coerce"
    )

    work["_place_text"] = work[cols["place"]].astype(str)

    work = work.sort_values(
        ["_key", "_place_num", "_place_text"],
        kind="stable",
        na_position="last"
    )

    analyses = {}

    for key, group in work.groupby("_key", sort=False):

        if not key:
            continue

        parts = [
            str(value).strip()
            for value in group[cols["morph"]]
            if str(value).strip()
            and str(value).strip().lower() != "nan"
        ]

        analysis = " + ".join(parts)

        if analysis:
            analyses.setdefault(key, [])

            if analysis not in analyses[key]:
                analyses[key].append(analysis)

    return analyses


# ============================================================
# 5. СОЗДАНИЕ СПИСКА СУФФИКСОВ ИЗ СЛОВАРЯ
# ============================================================

def build_suffix_inventory(df, cols):

    work = df[
        df[cols["status"]]
        .astype(str)
        .str.contains("суффикс", case=False, na=False)
    ]

    inventory = {}

    for _, row in work.iterrows():

        morph = row[cols["morph"]]

        if pd.isna(morph):
            continue

        morph_text = str(morph).strip()
        morph_key = normalize(morph_text)

        if not morph_key:
            continue

        forms = {morph_key}

        if cols["allomorph"] is not None:

            value = row[cols["allomorph"]]

            if not pd.isna(value):

                bracket_forms = re.findall(
                    r"\[([^\]]+)\]",
                    str(value)
                )

                if bracket_forms:
                    parts = bracket_forms
                else:
                    parts = re.split(
                        r"[,;/|]+",
                        str(value)
                    )

                for part in parts:

                    key = normalize(part)

                    if key:
                        forms.add(key)

        for form in forms:
            inventory.setdefault(form, set())
            inventory[form].add(morph_text)

    return inventory


# ============================================================
# 6. ЗАГРУЗКА ПОДГОТОВЛЕННЫХ EXCEL-ФАЙЛОВ
# ============================================================

def load_example_table(path, kind):

    if not path.exists():
        raise FileNotFoundError(
            f"Не найден файл: {path}"
        )

    df = pd.read_excel(path)

    morph_col = find_morpheme_column(df, kind)

    example_cols = [
        col
        for col in df.columns
        if "пример" in clean_name(col)
    ]

    if not example_cols:

        lemma_col = find_column(
            df,
            {"лемма", "lemma"}
        )

        if lemma_col is not None and lemma_col != morph_col:
            example_cols = [lemma_col]

    if not example_cols:
        raise ValueError(
            f"Не найдены столбцы со словами-примерами "
            f"в {path.name}. "
            f"Столбцы: {list(df.columns)}"
        )

    records = []

    for _, row in df.iterrows():

        value = row[morph_col]

        if pd.isna(value):
            continue

        label = str(value).strip()
        key = normalize(label)

        if not key:
            continue

        examples = []

        for col in example_cols:

            item = row[col]

            if pd.isna(item):
                continue

            item = str(item).strip()

            if (
                item
                and item.lower() not in ("nan", "none")
                and item not in examples
            ):
                examples.append(item)

        records.append({
            "kind": kind,
            "label": label,
            "label_key": key,
            "examples": examples[:3],
            "source": path.name
        })

    print(
        f"Загружено из {path.name}: {len(records)} записей"
    )

    return records


# ============================================================
# 7. ПОИСК ПРИСТАВОК ТОЛЬКО В НАЧАЛЕ СЛОВА
# ============================================================

def split_prefix_sequence(label):

    """
    Разделяет последовательность приставок на части.

    Например:
    рас+по -> ["рас", "по"]

    Если разделителей нет, возвращает одну приставку.
    """

    parts = [
        normalize(part)
        for part in re.split(
            r"[+\s,;/|]+",
            str(label)
        )
    ]

    return [part for part in parts if part]


def find_prefix_matches(word_key, prefix_records):

    """
    Возвращает уникальные гипотезы приставок.

    Правила:
    - отдельная приставка должна находиться в начале слова;
    - последовательность приставок проверяется целиком;
    - отдельные части последовательности не ищутся
      внутри слова;
    - одинаковые гипотезы не дублируются.
    """

    matches = {}

    for record in prefix_records:

        parts = split_prefix_sequence(record["label"])

        if not parts:
            continue

        # Проверяем полную последовательность.
        full_form = "".join(parts)

        if not word_key.startswith(full_form):
            continue

        # Последовательность из двух и более приставок.
        # Добавляем её как самостоятельную гипотезу.
        if len(parts) > 1:

            key = ("sequence", full_form)

            if key not in matches:
                matches[key] = {
                    "label": record["label"],
                    "examples": record["examples"],
                    "source": record["source"]
                }

        # Каждую отдельную приставку проверяем
        # только на соответствие началу слова.
        # Важно: в последовательности рас+по
        # приставка по не будет добавлена отдельно.
        if len(parts) == 1:

            prefix = parts[0]

            if word_key.startswith(prefix):

                key = ("single", prefix)

                if key not in matches:
                    matches[key] = {
                        "label": record["label"],
                        "examples": record["examples"],
                        "source": record["source"]
                    }

    return list(matches.values())


# ============================================================
# 8. ПОИСК СУФФИКСОВ ТОЛЬКО В КОНЦЕ СЛОВА
# ============================================================

def find_occurrences_at_word_end(word_key, fragment):

    if not fragment:
        return []

    if word_key.endswith(fragment):
        return [len(word_key) - len(fragment)]

    return []


def suffix_matches(record, word_key, inventory):

    label_key = record["label_key"]
    candidates = set()

    if label_key in inventory:
        candidates.add(label_key)

    parts = [
        normalize(part)
        for part in re.split(
            r"[+\s,;/|]+",
            record["label"]
        )
    ]

    parts = [part for part in parts if part]

    if (
        len(parts) > 1
        and all(part in inventory for part in parts)
    ):
        candidates.add("".join(parts))

    found = []

    for candidate in sorted(candidates):

        positions = find_occurrences_at_word_end(
            word_key,
            candidate
        )

        for pos in positions:
            found.append((candidate, pos))

    return found


# ============================================================
# 9. ПОЛУЧЕНИЕ РАЗБОРА СЛОВА-ПРИМЕРА
# ============================================================

def get_example_analysis(example, analyses):

    found = analyses.get(
        normalize(example),
        []
    )

    if found:
        return " / ".join(found)

    return "Разбор не найден"


# ============================================================
# 10. ЗАГРУЗКА ИСХОДНЫХ СЛОВ
# ============================================================

def load_input_words():

    if not INPUT_FILE.exists():
        raise FileNotFoundError(
            f"Не найден файл: {INPUT_FILE}"
        )

    df = pd.read_excel(INPUT_FILE)

    lemma_col = find_column(
        df,
        {"lemma"}
    )

    if lemma_col is None:
        raise ValueError(
            f"В word_analyses.xlsx нет столбца Lemma. "
            f"Столбцы: {list(df.columns)}"
        )

    words = (
        df[lemma_col]
        .dropna()
        .astype(str)
        .str.strip()
    )

    words = words[words != ""].drop_duplicates().tolist()

    return words


# ============================================================
# 11. ОСНОВНАЯ ПРОГРАММА
# ============================================================

def main():

    dictionary_df, cols = read_dictionary()

    example_analyses = build_example_analyses(
        dictionary_df,
        cols
    )

    suffix_inventory = build_suffix_inventory(
        dictionary_df,
        cols
    )

    print(
        f"Форм суффиксов и алломорфов в словаре: "
        f"{len(suffix_inventory)}"
    )

    prefix_records = []
    suffix_records = []

    for path in PREFIX_FILES:
        prefix_records.extend(
            load_example_table(path, "Приставки")
        )

    for path in SUFFIX_FILES:
        suffix_records.extend(
            load_example_table(path, "Суффиксы")
        )

    words = load_input_words()

    print(
        f"Исходных слов для обработки: {len(words)}"
    )

    results = []

    for word in words:

        word_key = normalize(word)

        if not word_key:
            continue

        # ----------------------------------------------------
        # ПОИСК ПРИСТАВОК
        # ----------------------------------------------------

        prefix_matches = find_prefix_matches(
            word_key,
            prefix_records
        )

        for match in prefix_matches:

            row = {
                "Исходное слово": word,
                "Тип морфемы": "Приставки",
                "Найденная морфема": match["label"],
                "Совпавшая форма из словаря": "",
                "Позиция в слове (с 1)": 1,
                "Источник": match["source"]
            }

            # Для каждой гипотезы оставляем один пример.
            example = (
                match["examples"][0]
                if match["examples"]
                else ""
            )

            row["Пример 1"] = example

            row["Разбор примера 1"] = (
                get_example_analysis(
                    example,
                    example_analyses
                )
                if example
                else ""
            )

            row["Пример 2"] = ""
            row["Разбор примера 2"] = ""
            row["Пример 3"] = ""
            row["Разбор примера 3"] = ""

            results.append(row)

        # ----------------------------------------------------
        # ПОИСК СУФФИКСОВ — БЕЗ ИЗМЕНЕНИЯ ЛОГИКИ
        # ----------------------------------------------------

        for record in suffix_records:

            matches = suffix_matches(
                record,
                word_key,
                suffix_inventory
            )

            for matched_form, position in matches:

                row = {
                    "Исходное слово": word,
                    "Тип морфемы": "Суффиксы",
                    "Найденная морфема": record["label"],
                    "Совпавшая форма из словаря": matched_form,
                    "Позиция в слове (с 1)": position + 1,
                    "Источник": record["source"]
                }

                for i in range(1, 4):

                    example = (
                        record["examples"][i - 1]
                        if len(record["examples"]) >= i
                        else ""
                    )

                    row[f"Пример {i}"] = example

                    row[f"Разбор примера {i}"] = (
                        get_example_analysis(
                            example,
                            example_analyses
                        )
                        if example
                        else ""
                    )

                results.append(row)

    # --------------------------------------------------------
    # СОХРАНЕНИЕ РЕЗУЛЬТАТОВ
    # --------------------------------------------------------

    columns = [
        "Исходное слово",
        "Тип морфемы",
        "Найденная морфема",
        "Совпавшая форма из словаря",
        "Позиция в слове (с 1)",
        "Пример 1",
        "Разбор примера 1",
        "Пример 2",
        "Разбор примера 2",
        "Пример 3",
        "Разбор примера 3",
        "Источник"
    ]

    result_df = pd.DataFrame(results)

    if result_df.empty:

        result_df = pd.DataFrame(
            columns=columns
        )

    else:

        for col in columns:

            if col not in result_df.columns:
                result_df[col] = ""

        result_df = result_df[columns]

        # Удаляем полные дубликаты.
        result_df = result_df.drop_duplicates()

    result_df.to_excel(
        OUTPUT_FILE,
        index=False
    )

    prefix_count = (
        result_df["Тип морфемы"] == "Приставки"
    ).sum()

    suffix_count = (
        result_df["Тип морфемы"] == "Суффиксы"
    ).sum()

    print("\n===================================")
    print("ОБРАБОТКА ЗАВЕРШЕНА")
    print("===================================")

    print(f"Обработано слов: {len(words)}")
    print(f"Совпадений по приставкам: {prefix_count}")
    print(f"Совпадений по суффиксам: {suffix_count}")
    print(f"\nРезультат сохранён: {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
