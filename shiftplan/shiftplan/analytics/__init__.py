# -*- coding: utf-8 -*-
"""Аналитика смены: пакетный импорт GPS и опора на снимок плана.

Пакет принимает UTF-8 CSV с точками трекеров, связывает трекер с машиной
на момент фиксации по справочнику интервалов действия (UTC) и сохраняет:

- сырые байты файла — локально, в SQLite (таблица ``raw_files``);
- нормализованные точки — в SQLite (таблица ``gps_points``), порядок
  нормализован по времени фиксации (``seq`` среди принятых точек);
- отчёт об импорте — счётчики принятых, дублей, конфликтов, невалидных
  и непривязанных записей + диагностируемые строки с причиной.

Ключи согласованы со снимком выданного плана (``shiftplan/snapshot.py``,
задание №1) через документированный контракт:

- ``shift_id`` — строка ``"<zone>/<YYYY-MM-DD>"`` (дата начала шкалы
  планирования в его локальной зоне), как у версий снимка;
- ``vehicle_id`` — идентификаторы машин из ``versions[i].vehicles[].id``.

Повтор импорта того же файла (та же контрольная сумма, та же смена и та же
конфигурация импорта) идемпотентен: возвращается существующий пакет,
данные не дублируются. Конфликтующие строки остаются в базе с состоянием
``conflict`` и причиной — доступны для разбора.

Модули: ``gps`` (ядро импорта и отчёта), ``cli`` (командная строка).
Описание формата CSV — в ``GPS_CSV.md``, минимальные примеры — в
``shiftplan/examples/`` (``gps_minimal.csv``, ``trackers_minimal.csv``).
"""
from .gps import (ImportError_, REQUIRED_HEADERS, OPTIONAL_HEADERS,
                  get_report, import_gps, list_points,
                  load_tracker_directory, open_db)
from .protocol import ConflictError, ProtocolStore, event_contract
from .match import match_track, split_fragments
from .compare import compare_plan, analyze_shift
from .calibration import (collect_observations, fit_profile, evaluate_profile,
                          approve_profile, rollback_profile)

__all__ = ["ImportError_", "REQUIRED_HEADERS", "OPTIONAL_HEADERS",
           "get_report", "import_gps", "list_points",
           "load_tracker_directory", "open_db", "ConflictError",
           "ProtocolStore", "event_contract"]
__all__ += ["match_track", "split_fragments", "compare_plan", "analyze_shift"]
__all__ += ["collect_observations", "fit_profile", "evaluate_profile",
            "approve_profile", "rollback_profile"]
