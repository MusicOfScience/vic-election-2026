"""Moved to ``elections_engine.groups`` (shared engine, PR 2). Kept so older imports still work."""
import sys

from elections_engine import groups as _module

sys.modules[__name__] = _module
