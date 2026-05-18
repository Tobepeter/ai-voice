from __future__ import annotations

import re


def cer(reference: str, hypothesis: str) -> float:
    reference_chars = list(normalize_text(reference, remove_spaces=True))
    hypothesis_chars = list(normalize_text(hypothesis, remove_spaces=True))
    if not reference_chars:
        return 0.0 if not hypothesis_chars else 1.0
    return edit_distance(reference_chars, hypothesis_chars) / len(reference_chars)


def wer(reference: str, hypothesis: str) -> float:
    reference_words = normalize_text(reference).split()
    hypothesis_words = normalize_text(hypothesis).split()
    if not reference_words:
        return 0.0 if not hypothesis_words else 1.0
    return edit_distance(reference_words, hypothesis_words) / len(reference_words)


def normalize_text(text: str, remove_spaces: bool = False) -> str:
    text = text.lower().strip()
    text = re.sub(r"[^\w\s\u4e00-\u9fff]", "", text)
    text = re.sub(r"\s+", " ", text)
    if remove_spaces:
        text = text.replace(" ", "")
    return text


def edit_distance(left: list[str], right: list[str]) -> int:
    previous = list(range(len(right) + 1))
    for left_index, left_item in enumerate(left, start=1):
        current = [left_index]
        for right_index, right_item in enumerate(right, start=1):
            insert = current[right_index - 1] + 1
            delete = previous[right_index] + 1
            replace = previous[right_index - 1] + (left_item != right_item)
            current.append(min(insert, delete, replace))
        previous = current
    return previous[-1]
