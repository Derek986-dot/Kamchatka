# -*- coding: utf-8 -*-
"""Генератор синтетических смен и сквозное демо аналитики.

Пакет отделён от библиотеки ``shiftplan.analytics`` (GPS/протоколы/сравнение):
генератор зависит от планировщика, но не входит в боевой контур аналитики.

Запуск из ``backend/shiftplan``::

    python -m shiftplan.simulator --map input.json --out out/sim
    python -m shiftplan.simulator.demo --map input.json --out out/demo
"""
