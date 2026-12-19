"""Moved to ``elections_engine.flows`` (shared engine, PR 2). Kept so older imports still work."""
import sys

from elections_engine import flows as _module

sys.modules[__name__] = _module
