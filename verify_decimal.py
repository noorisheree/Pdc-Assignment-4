"""Independent check (NOT part of the timed code).

Recomputes everything from input.csv with Python's `decimal` module (ROUND_HALF_UP) and
plain sorted() ranking, then compares with the three files written by a version.
usage: python3 verify_decimal.py --input input.csv --outdir out_serial
"""
import argparse
import csv
import os
from collections import defaultdict
from decimal import Decimal, ROUND_HALF_UP

GR = [(85, "A", "4.00"), (80, "A-", "3.67"), (75, "B+", "3.33"), (70, "B", "3.00"),
      (65, "B-", "2.67"), (60, "C+", "2.33"), (55, "C", "2.00"), (50, "C-", "1.67"), (0, "F", "0.00")]
ORDER = [g[1] for g in GR]


def grade(m):
    for lo, name, gp in GR:
        if m >= lo:
            return name, Decimal(gp)


ap = argparse.ArgumentParser()
ap.add_argument("--input", default="input.csv"); ap.add_argument("--outdir", required=True)
a = ap.parse_args()

num = defaultdict(Decimal); den = defaultdict(int); klass = {}; dist = defaultdict(int)
with open(a.input) as f:
    r = csv.reader(f); next(r)
    for sid, k, course, cr, m in r:
        sid, k, cr, m = int(sid), int(k), int(cr), int(m)
        g, gp = grade(m)
        num[sid] += gp * cr; den[sid] += cr; klass[sid] = k; dist[(course, g)] += 1
gpa = {s: (num[s] / den[s]).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP) for s in num}

exp_gpa = ["student_id,gpa"] + ["%d,%s" % (s, gpa[s]) for s in sorted(gpa)]
by_class = defaultdict(list)
for s, g in gpa.items():
    by_class[klass[s]].append((s, g))
exp_rank = ["class_id,student_id,gpa,rank"]
for k in sorted(by_class):
    lst = sorted(by_class[k], key=lambda t: (-t[1], t[0]))
    prev, rank = None, 0
    for pos, (s, g) in enumerate(lst, 1):
        if g != prev:
            rank, prev = pos, g
        exp_rank.append("%d,%d,%s,%d" % (k, s, g, rank))
exp_dist = ["course_code,grade,count"] + ["C%02d,%s,%d" % (c, g, dist[("C%02d" % c, g)])
                                          for c in range(1, 41) for g in ORDER]
ok = True
for name, exp in (("gpa.csv", exp_gpa), ("ranks.csv", exp_rank), ("distribution.csv", exp_dist)):
    got = open(os.path.join(a.outdir, name)).read().split("\n")
    got = [x for x in got if x != ""]
    same = got == exp
    ok &= same
    print("%-18s %s (%d lines)" % (name, "MATCH" if same else "DIFFERENT", len(exp)))
print("DECIMAL CHECK:", "PASS" if ok else "FAIL")
