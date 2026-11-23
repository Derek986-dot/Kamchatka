# -*- coding: utf-8 -*-
"""Совместимость: см. ``shiftplan.simulator.simulate`` (ALG-11)."""
from shiftplan.simulator.simulate import *  # noqa: F401,F403
from shiftplan.simulator.simulate import main  # noqa: F401

if __name__ == "__main__":
    raise SystemExit(main())
