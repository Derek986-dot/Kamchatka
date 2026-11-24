# -*- coding: utf-8 -*-
"""Совместимость для старого имени ``xlsx_io``.

Канонический модуль — ``shiftplan.xlsx_io``: он ставится вместе с пакетом и
не занимает общее имя в site-packages. Этот файл остаётся только в дереве
исходников (``backend/shiftplan``), чтобы не сломать привычные команды и
импорты при работе из репозитория:

    python xlsx_io.py export [input.json] [demo_input.xlsx]
    python -m shiftplan.xlsx_io export [input.json] [demo_input.xlsx]
"""
from shiftplan.xlsx_io import (  # noqa: F401
    DATA, HERE, export, import_xlsx, main,
)

if __name__ == "__main__":
    raise SystemExit(main())
