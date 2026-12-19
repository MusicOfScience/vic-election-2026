"""Region of each NSW Legislative Assembly district, for the regional swing term.

Four broad regions, assigned by the district's location (a judgement, not an
official NSWEC or ABS classification): Greater Sydney, Hunter and Central Coast,
Illawarra and South Coast, and the rest of NSW. Covers the 2023 districts and the
five 2015-2019 districts abolished in the 2021 redistribution.
"""
from __future__ import annotations

SYDNEY = "Greater Sydney"
HUNTER = "Hunter and Central Coast"
ILLAWARRA = "Illawarra and South Coast"
REGIONAL = "Rest of NSW"

_BY_REGION = {
    SYDNEY: """auburn badgerys-creek balmain bankstown blacktown blue-mountains cabramatta camden campbelltown
        canterbury castle-hill coogee cronulla davidson drummoyne east-hills epping fairfield granville hawkesbury
        heathcote heffron holsworthy hornsby kellyville kogarah lane-cove leppington liverpool londonderry
        macquarie-fields manly maroubra miranda mount-druitt newtown north-shore oatley parramatta penrith pittwater
        prospect riverstone rockdale ryde strathfield summer-hill sydney vaucluse wahroonga wakehurst willoughby
        winston-hills wollondilly baulkham-hills ku-ring-gai lakemba mulgoa seven-hills""",
    HUNTER: """cessnock charlestown gosford lake-macquarie maitland newcastle port-stephens swansea terrigal
        the-entrance wallsend wyong""",
    ILLAWARRA: "keira kiama shellharbour wollongong south-coast bega",
    REGIONAL: """albury ballina barwon bathurst clarence coffs-harbour cootamundra dubbo goulburn lismore monaro
        murray myall-lakes northern-tablelands orange oxley port-macquarie tamworth tweed upper-hunter wagga-wagga""",
}

REGION = {slug: region for region, text in _BY_REGION.items() for slug in text.split()}


def region_of(slug: str) -> str:
    if slug not in REGION:
        raise KeyError(f"no region for NSW district {slug!r}: add it to regions.py")
    return REGION[slug]
