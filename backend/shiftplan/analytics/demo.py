# -*- coding: utf-8 -*-
"""Совместимость: см. ``shiftplan.simulator.demo`` (ALG-11)."""
from shiftplan.simulator.demo import *  # noqa: F401,F403
from shiftplan.simulator.demo import main  # noqa: F401

if __name__ == "__main__":
    raise SystemExit(main())
