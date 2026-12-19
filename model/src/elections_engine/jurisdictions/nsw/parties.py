"""NSWEC party codes (as printed on the VTR pages) mapped to engine groups.

Codes differ between elections: Labor is LAB in 2015 and 2019 and ALP in 2023,
Country Labor is CLP, the Nationals are NP in 2015 and NAT later, One Nation is
PHON in 2019 and ON in 2023. Independents print as IND or with no code.
Shooters, Fishers and Farmers (SFF) stays in RMIN until PR 4 gives it its own
group. Codes marked "assumed" are small parties whose placement is a judgement.
"""
from __future__ import annotations

PARTY_GROUP = {
    "ALP": "ALP", "LAB": "ALP", "CLP": "ALP",          # Labor, Country Labor
    "LIB": "LIB",
    "NAT": "NAT", "NP": "NAT",
    "GRN": "GRN",
    "ON": "ONP", "PHON": "ONP",
    "SA": "VS",                                        # Socialist Alliance
    "SFF": "RMIN",                                     # Shooters, Fishers and Farmers
    "CDP": "RMIN",                                     # Christian Democratic Party
    "AC": "RMIN",                                      # Australian Conservatives
    "LDP": "RMIN",                                     # Liberal Democrats
    "NLT": "RMIN",                                     # No Land Tax
    "ORP": "RMIN",                                     # Outdoor Recreation Party
    "IMOP": "RMIN",                                    # Informed Medical Options (assumed right minor)
    "SBP": "RMIN",                                     # Small Business Party (assumed)
    "AJP": "LMIN",                                     # Animal Justice
    "KSO": "LMIN",                                     # Keep Sydney Open
    "LCP": "LMIN",                                     # Legalise Cannabis
    "ACP": "LMIN",                                     # Australian Cyclists Party
    "FLUX": "LMIN",                                    # Flux (assumed)
    "SAP": "LMIN",                                     # Sustainable Australia (assumed left minor)
    "PEP": "IND",                                      # People's party, unplaced (assumed neutral)
    "UP": "IND",                                       # Unity Party, unplaced (assumed neutral)
    "IND": "IND", "": "IND",
}


def nsw_group(code: object) -> str:
    key = "" if code is None or (isinstance(code, float) and code != code) else str(code).strip().upper()
    if key not in PARTY_GROUP:
        raise KeyError(f"unmapped NSWEC party code {key!r}: add it to PARTY_GROUP")
    return PARTY_GROUP[key]
