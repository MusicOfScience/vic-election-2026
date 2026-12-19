"""Shared election-forecast engine.

Jurisdiction-neutral pieces live here: the cycle contract, groups, poll and
spatial layers, the origin-tracked preference count, flow fitting and scoring.
Each jurisdiction supplies a rules file (``model/jurisdictions/<id>.yml``) and a
loader package (``elections_engine.jurisdictions.<id>``) that turns its
electoral commission's files into ``Cycle`` objects.
"""
