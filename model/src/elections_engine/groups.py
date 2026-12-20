"""Candidate groups and model families shared by every cycle.

A *group* is the unit the preference count works on (one candidate per group
per district, except independents, who are each their own contender).  A
*family* is the unit polls report and the spatial model swings.
"""
from __future__ import annotations

import re

GROUPS = ("ALP", "LIB", "NAT", "ONP", "GRN", "VS", "RMIN", "LMIN", "IND")
FAMILY_OF = {"ALP": "ALP", "LIB": "LIB_NAT", "NAT": "LIB_NAT", "ONP": "ONP", "GRN": "GRN",
             "VS": "OTH_IND", "RMIN": "OTH_IND", "LMIN": "OTH_IND", "IND": "OTH_IND"}

_RIGHT_MINOR = ("FAMILY FIRST", "DLP", "DEMOCRATIC LABOR", "DEMOCRATIC LABOUR", "LABOUR DLP", "CHRISTIAN",
                "COUNTRY ALLIANCE", "RISE UP", "FREEDOM", "LIBERAL DEMOCRAT", "LIBERTARIAN", "SHOOTERS",
                "TRUMPET", "UNITED AUSTRALIA", "PALMER", "KATTER", "CITIZENS", "AUSTRALIA FIRST",
                "PROTECTIONIST", "ANNING", "CONSERVATIVE", "GREAT AUSTRALIAN", "FEDERATION", "RENNICK",
                "AUSTRALIAN COUNTRY", "VOICE FOR THE WEST", "VALUES", "REPUBLICAN", "WEST PARTY",
                "NEW DEMOCRATS", "HEALTH AUSTRALIA", "TNL", "NON-CUSTODIAL")
_LEFT_MINOR = ("ANIMAL JUSTICE", "SEX PARTY", "REASON", "LEGALISE CANNABIS", "SUSTAINABLE", "JUSTICE PARTY",
               "HINCH", "FUSION", "SCIENCE", "SECULAR", "DRUG LAW", "EUTHANASIA", "ARTS PARTY", "CYCLISTS",
               "EQUALITY", "PROGRESSIVES", "RENEWABLE", "CLIMATE", "DEMOCRATS", "TRANSPORT MATTERS",
               "PIRATE", "XENOPHON", "STABLE POPULATION", "BULLET TRAIN", "AFFORDABLE HOUSING",
               "SENATOR ONLINE", "SOCIALIST EQUALITY")


def group_of(party: object) -> str:
    """Map a party label from any VEC or AEC era to a model group."""
    text = "" if party is None or (isinstance(party, float) and party != party) else str(party)
    p = re.sub(r"\s+", " ", text.upper()).strip()
    if p in {"", "IND", "INDEPENDENT", "NON AFFILIATED", "NON-AFFILIATED", "AUSTRALIAN INDEPENDENTS"}:
        return "IND"
    if "ONE NATION" in p:
        return "ONP"
    if "SOCIALIST" in p and "EQUALITY" not in p:
        return "VS"
    if "GREEN" in p:
        return "GRN"
    if "DLP" in p or "DEMOCRATIC LABOR" in p or "DEMOCRATIC LABOUR" in p:
        return "RMIN"
    if "LABOR" in p or p == "ALP":
        return "ALP"
    if "LIBERAL DEMOCRAT" in p:
        return "RMIN"
    if "LIBERAL NATIONAL" in p:  # LNP (Qld) stands one Coalition candidate and counts as LIB
        return "LIB"
    if "NATIONAL" in p and "CONSERVATIVE" not in p:
        return "NAT"
    if "LIBERAL" in p or p in {"COALITION", "LIBERAL/NATIONAL COALITION"}:
        return "LIB"
    if any(k in p for k in _RIGHT_MINOR):
        return "RMIN"
    if any(k in p for k in _LEFT_MINOR):
        return "LMIN"
    # Unknown micro-parties are treated as ideologically neutral contenders.
    return "IND"
