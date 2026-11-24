# -*- coding: utf-8 -*-
"""Консоль: гарантировать, что русский текст не роняет CLI.

На Windows с кодовой страницей cp1252/cp437 ``print`` русской строки бросает
``UnicodeEncodeError``. Для argparse это значит, что ``--help`` падает
трейсбеком вместо справки, а для CLI — что первый же информационный вывод
обрывает запуск. Здесь stdout/stderr один раз переводятся в UTF-8, если
текущая кодировка не умеет кириллицу; на UTF-8/cp866/cp1251 ничего не меняется.
"""
import sys

PROBE = "Снегоплан"


def _can_encode(stream):
    encoding = (getattr(stream, "encoding", "") or "").lower()
    if not encoding:
        return True  # не файл/поток с кодировкой (например StringIO) — не трогаем
    try:
        PROBE.encode(encoding)
    except (LookupError, UnicodeEncodeError):
        return False
    return True


def configure_stdio():
    """Перевести stdout/stderr в UTF-8, если они не переживают кириллицу."""
    for stream in (sys.stdout, sys.stderr):
        if stream is None or _can_encode(stream):
            continue
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError, OSError):  # pragma: no cover
            pass
