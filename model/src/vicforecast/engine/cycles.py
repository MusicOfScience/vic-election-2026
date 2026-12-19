"""Moved to ``elections_engine.jurisdictions.vic.cycles`` (shared engine, PR 2). Kept so older imports still work."""
import sys

from elections_engine.jurisdictions.vic import cycles as _module

sys.modules[__name__] = _module
