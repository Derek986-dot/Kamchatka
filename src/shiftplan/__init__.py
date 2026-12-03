"""Расчёт смены снегоуборочной техники (синтетический детерминированный демо-вход).

Конвейер:
  1. router   -- время перемещения по классам (Dijkstra, светофоры, габариты)
  2. plows    -- задачи плугов и симуляция маршрутов (маршрутизацию делает HGS)
  3. loading  -- валы после проходов, погрузка погрузчиком, карусель самосвалов
  4. plan     -- сводный JSON плана: таймлайны, события дорог, метрики
"""

import contextlib
from importlib.metadata import PackageNotFoundError
from importlib.metadata import version as _version

__version__ = "0.1.0"

with contextlib.suppress(PackageNotFoundError):  # running directly from a source checkout
    __version__ = _version("snegoplan")

from .domain.model import Problem  # noqa: F401
from .plan import build_plan  # noqa: F401
