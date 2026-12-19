"""Jurisdiction rules files (``model/jurisdictions/<id>.yml``)."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import yaml

RULES_DIR = Path(__file__).resolve().parents[2] / "jurisdictions"


@dataclass(frozen=True)
class Rules:
    id: str
    name: str
    raw: dict

    @property
    def assembly(self) -> dict:
        return self.raw["assembly"]

    @property
    def council(self) -> dict:
        return self.raw["council"]

    @property
    def flows(self) -> dict:
        return self.raw["flows"]

    def flow_dir(self, model_root: Path) -> Path:
        return Path(model_root).resolve().parent / self.flows["directory"]

    def federal_before(self, year: int) -> int:
        return int(self.flows["federal_election_before"][year])

    def council_quota(self, formal: float, seats: int) -> float:
        if self.council["quota"] != "droop":
            raise NotImplementedError(f"{self.id}: quota rule {self.council['quota']!r}")
        return formal / (seats + 1)


def load_rules(jurisdiction: str) -> Rules:
    raw = yaml.safe_load((RULES_DIR / f"{jurisdiction}.yml").read_text())
    raw["flows"]["federal_election_before"] = {int(k): int(v) for k, v in raw["flows"]["federal_election_before"].items()}
    return Rules(raw["id"], raw["name"], raw)
