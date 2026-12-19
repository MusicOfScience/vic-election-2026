"""Moved to ``elections_engine.simulate`` (shared engine, PR 2). Kept so older imports still work."""
import sys

from elections_engine import simulate as _module

sys.modules[__name__] = _module
