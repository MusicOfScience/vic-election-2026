"""Moved to ``elections_engine.jurisdictions.vic.count_check`` (shared engine, PR 2). Kept so older imports still work."""
import sys

from elections_engine.jurisdictions.vic import count_check as _module

sys.modules[__name__] = _module
