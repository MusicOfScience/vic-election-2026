"""The one data contract every jurisdiction loader produces."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

import numpy as np
import pandas as pd


@dataclass
class Cycle:
    year: int
    families: tuple[str, ...]
    cutoff: date
    polls: pd.DataFrame                 # date, pollster, n, <family shares in %>
    districts: pd.DataFrame             # district_id, name, region, incumbent, <prior family shares, sum 1>
    ballot: pd.DataFrame                # district_id, candidate, group, family
    group_priors: dict = field(default_factory=dict)   # group -> mean district share when contesting (prior cycle)
    district_group_priors: dict = field(default_factory=dict)  # (district, group) -> prior-cycle share
    outcome: dict | None = None         # scoring only
    preference_prior: np.ndarray | None = None  # family x family transfer prior for the family-level count
