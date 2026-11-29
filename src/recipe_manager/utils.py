"""Вспомогательные функции: фильтрация рецептов и форматирование чисел."""

from __future__ import annotations

from collections.abc import Iterable

from .models import RecipeSummary


def split_filter_words(filter_text: str) -> list[str]:
    # заменяет все не буквы на пробелы, опускает регистр, и разбивает на слова
    return "".join(ch if ch.isalpha() else " " for ch in filter_text.lower()).split()

    # return [w for w in filter_text.strip().split() if w]


def _word_is_hit(filter_word: str, candidate_words: Iterable[str]) -> bool:
    fw = filter_word.lower()
    for cw in candidate_words:
        if cw.lower().startswith(fw):
            return True
    return False


def recipe_matches_filter(
    summary: RecipeSummary, filter_words: list[str], and_mode: bool
) -> bool:
    """Реализует правило фильтрации, описанное в ТЗ.

    Слово фильтра даёт совпадение, если оно является началом (или совпадает
    полностью, регистронезависимо) одного из слов названия рецепта или
    одного из его тегов. Рецепт проходит фильтр, если совпадение дают все
    слова фильтра (and_mode=True) либо хотя бы одно (and_mode=False).
    """
    if not filter_words:
        return True
    name_words = split_filter_words(summary.name)
    tag_words = [
        tag.lower() for tag in summary.tags
    ]  # теги сравниваются целиком, а не по словам внутри тега

    hits = []
    for fw in filter_words:
        hit = _word_is_hit(fw, name_words) or _word_is_hit(fw, tag_words)
        hits.append(hit)

    return all(hits) if and_mode else any(hits)


def format_quantity(value: float, decimals: int) -> str:
    """Форматирует число с фиксированным числом знаков после запятой.

    При отображении моноширинным шрифтом (Consolas) и выравнивании ячейки
    по правому краю это даёт визуальное выравнивание по десятичной точке,
    так как позиция точки от правого края всегда одинакова.
    """
    if decimals <= 0:
        return f"{round(value):d}"
    positions = decimals + 4 + 1
    return f"{value:{positions}.{decimals}f}"


def scale_factor(original_sum: float, desired: float) -> float:
    """Коэффициент пересчёта количеств продуктов под нужный выход.

    original_sum — сумма количеств продуктов в рецепте, desired — желаемое
    значение этой суммы. При нулевых/отрицательных значениях пересчёт
    не выполняется (коэффициент 1).
    """
    if original_sum <= 0 or desired <= 0:
        return 1.0
    return desired / original_sum


def plural_ru(n: int, forms: tuple[str, str, str]) -> str:
    """
    forms = (форма_для_1, форма_для_2_4, форма_для_5_0)
    Пример: ('порция', 'порции', 'порций')
    """
    n = abs(n)
    if n % 100 in (11, 12, 13, 14):
        return forms[2]
    last = n % 10
    if last == 1:
        return forms[0]
    if last in (2, 3, 4):
        return forms[1]
    return forms[2]


def wrap_lines(lines: list[str], width: int) -> list[str]:
    """
    Разбивает входные строки на слова и переупаковывает их в строки
    длиной не более `width` символов.

    :param lines: исходные строки
    :param width: максимальная ширина строки (в символах)
    :return: список строк, каждая длиной <= width
    """
    if width <= 0:
        raise ValueError("width должен быть положительным целым числом")

    # 1) Разбиваем все входные строки на слова
    words: list[str] = []
    for line in lines:
        words.extend(line.split())

    # 2) Собираем из слов строки длиной не более width
    result: list[str] = []
    current: list[str] = []
    current_len = 0

    for word in words:
        # Если слово само по себе длиннее width — режем его принудительно
        if len(word) > width:
            # Сначала «сбросим» накопленное
            if current:
                result.append(" ".join(current))
                current, current_len = [], 0

            # Разбиваем длинное слово на куски по width
            for i in range(0, len(word), width):
                chunk = word[i : i + width]
                # последний кусок может быть короче — оставим его как
                # начало новой строки, чтобы можно было «приклеить» следующее слово
                if len(chunk) == width:
                    result.append(chunk)
                else:
                    current = [chunk]
                    current_len = len(chunk)
            continue

        # Обычное слово: пробуем добавить в текущую строку
        # +1 — на пробел-разделитель
        add_len = len(word) + (1 if current else 0)
        if current_len + add_len <= width:
            current.append(word)
            current_len += add_len
        else:
            result.append(" ".join(current))
            current = [word]
            current_len = len(word)

    if current:
        result.append(" ".join(current))

    return result
