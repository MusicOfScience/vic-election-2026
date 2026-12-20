"""Parse 2019 notional first preferences and two-candidate votes on the 2021 boundaries from the
layout text of Antony Green, '2020/21 NSW Redistribution: Analysis of Final Electoral Boundaries'
(NSW Parliamentary Research Service, Background Paper 01/2021). Usage: pdftotext -layout paper.pdf x.txt; python this.py x.txt"""
import re, csv, sys
lines = open(sys.argv[1]).read().splitlines()
tok = re.compile(r"\d+(?:\.\d+)?")
out = []; bad = []
for i, l in enumerate(lines):
    if not l.startswith("Redistributed Totals"):
        continue
    j = i - 1
    while not lines[j].strip():
        j -= 1
    name = re.sub(r"\s*\((formerly .*|New District)\)$", "", lines[j].strip())
    c2, p2 = l.index("2-Candidate"), l.index("2-Party")
    rows = []; k = i + 2
    while not lines[k].strip().startswith("Formal Vote"):
        row = lines[k]
        if row.strip():
            nums = [(m.start(), m.group()) for m in tok.finditer(row)]
            first = next(s for s, _ in nums)
            party = row[:first].strip()
            fp = [v for _, v in nums[:2]]
            tc = [v for s, v in nums[2:3] if s < p2 - 6]
            if len(fp) != 2 or not party:
                bad.append((name, row)); k += 1; continue
            rows.append((party, int(fp[0]), float(fp[1]), int(tc[0]) if tc else ""))
        k += 1
    formal = int(re.findall(r"\d+", lines[k])[0])
    enrol = next(int(re.findall(r"\d+", x)[0]) for x in lines[k:k + 6] if x.strip().startswith("Redistribution enrolment"))
    if sum(r[1] for r in rows) != formal:
        bad.append((name, "first preferences do not sum to formal"))
    # The 2-candidate column sums each transferred area's own final pair, so it can list more than two
    # parties (Liberal and National separately, or a third party where an area had another final pair).
    for party, v, p, tcp in rows:
        out.append({"district": name, "slug": name.lower().replace(" ", "-"), "party": party, "first_preference_votes": v, "first_preference_pct": p,
                    "two_candidate_votes": tcp, "formal_votes": formal, "enrolment": enrol})
w = csv.DictWriter(sys.stdout, fieldnames=list(out[0])); w.writeheader(); w.writerows(out)
print(len({r["district"] for r in out}), "districts", len(bad), "problems", bad[:10], file=sys.stderr)
