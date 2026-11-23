# -*- coding: utf-8 -*-
"""Разбор ISO 8601 одинаково на всём поддерживаемом Python (3.10+).

На Python 3.10 ``datetime.fromisoformat`` не понимает суффикс ``Z``.
Единая точка разбора убирает расхождение между версиями интерпретатора.
"""
from datetime import datetime


def parse_iso8601(value):
    """ISO 8601 -> datetime; ``...Z`` трактуется как UTC (как и ``+00:00``)."""
    if not isinstance(value, str):
        raise TypeError("ожидалась строка ISO 8601")
    text = value.strip()
    if not text:
        raise ValueError("пустая метка времени")
    if text.endswith(("Z", "z")):
        text = text[:-1] + "+00:00"
    return datetime.fromisoformat(text)
