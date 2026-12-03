"""Общие настройки тестов: делаем доступными ``tests.support`` и ``support``."""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

for _path in (ROOT, HERE):
    if _path not in sys.path:
        sys.path.insert(0, _path)
