"""Shared constants and helpers for the Examination Branch results program.

All arithmetic is done with WHOLE NUMBERS (grade points in hundredths), so the
serial and parallel versions always give bit-for-bit identical files.
"""
import os
import sys
import time
from array import array

REG_DIGITS = "0235135"          # full Reg# (digits only)
SEED = int(REG_DIGITS)          # random seed = 235135
D = int(REG_DIGITS[-1])         # last digit d = 5
N_START = (D + 1) * 200_000     # starting N = 1,200,000
N_STEP = 1_000_000              # size-rule increment
NUM_CLASSES = 20
NUM_COURSES = 40
RECORDS_PER_STUDENT = 5

GRADES = ["A", "A-", "B+", "B", "B-", "C+", "C", "C-", "F"]
# grade points in HUNDREDTHS (4.00 -> 400) so everything stays an integer
GP100 = [400, 367, 333, 300, 267, 233, 200, 167, 0]


def _build_lut():
    """marks (0..100) -> grade index 0..8"""
    lut = []
    for m in range(101):
        if m >= 85: g = 0
        elif m >= 80: g = 1
        elif m >= 75: g = 2
        elif m >= 70: g = 3
        elif m >= 65: g = 4
        elif m >= 60: g = 5
        elif m >= 55: g = 6
        elif m >= 50: g = 7
        else: g = 8
        lut.append(g)
    return lut


GRADE_OF_MARK = _build_lut()                       # marks -> grade index
POINTS_OF_MARK = [GP100[g] for g in GRADE_OF_MARK]  # marks -> grade points x100


class Data:
    """Compact in-memory copy of input.csv (8 bytes per record, no Python objects)."""
    __slots__ = ("n", "s", "sid", "cls", "course", "cr", "marks")


def load_input(path):
    """Read input.csv fully into compact typed arrays (NOT timed)."""
    sid = array("i"); cls = array("b"); course = array("b")
    cr = array("b"); marks = array("b")
    with open(path, "r") as f:
        f.readline()  # header
        for line in f:
            a, b, c, d, e = line.split(",")
            sid.append(int(a)); cls.append(int(b)); course.append(int(c[1:]) - 1)
            cr.append(int(d)); marks.append(int(e))
    data = Data()
    data.n = len(sid)
    data.s = data.n // RECORDS_PER_STUDENT
    data.sid, data.cls, data.course, data.cr, data.marks = sid, cls, course, cr, marks
    return data


def process_range(data, lo, hi):
    """Stage 1 (data-parallel): grade every record in [lo,hi) and build PARTIAL results.

    Returns per-student partial sums (grade-points x credit-hours, credit-hours,
    class) and a PRIVATE grade-distribution counter (course*9 + grade).
    No shared state is touched, so no locks are needed.
    """
    s1 = data.s + 1
    pts = array("i", bytes(4 * s1))
    crd = array("i", bytes(4 * s1))
    cl = array("b", bytes(s1))
    dist = array("i", bytes(4 * NUM_COURSES * 9))
    lut_g = GRADE_OF_MARK
    lut_p = POINTS_OF_MARK
    for s, k, co, c, m in zip(data.sid[lo:hi], data.cls[lo:hi], data.course[lo:hi],
                              data.cr[lo:hi], data.marks[lo:hi]):
        pts[s] += lut_p[m] * c
        crd[s] += c
        cl[s] = k
        dist[co * 9 + lut_g[m]] += 1
    return pts, crd, cl, dist


def rank_class(sids, pts, crd):
    """Stage 3: GPA + competition ranking for ONE class (needs all its GPAs first).

    GPA (hundredths) = round-half-up( sum(points x credits) / sum(credits) )
                     = (2*P + C) // (2*C)   -- exact integer arithmetic.
    Returns three compact int arrays (sids ordered by rank, gpas, ranks).
    Ties share a rank and the next rank is skipped (3.90, 3.75, 3.75, 3.60 -> 1, 2, 2, 4).
    """
    big = 1 << 24
    keyed = [((400 - (2 * p + c) // (2 * c)) * big + s) for s, p, c in zip(sids, pts, crd)]
    keyed.sort()                                    # highest GPA first, then lowest student id
    n = len(keyed)
    out_s = array("i", bytes(4 * n)); out_g = array("i", bytes(4 * n)); out_r = array("i", bytes(4 * n))
    prev_g = -1
    rank = 0
    for pos, key in enumerate(keyed):
        g = 400 - (key >> 24)
        if g != prev_g:
            rank = pos + 1
            prev_g = g
        out_s[pos] = key & (big - 1); out_g[pos] = g; out_r[pos] = rank
    return out_s, out_g, out_r


def bucket_by_class(S, pts, crd, cl):
    """Group students by class (cheap O(S) pass).  Returns 20 tuples of compact arrays."""
    sids = [array("i") for _ in range(NUM_CLASSES + 1)]
    pl = [array("i") for _ in range(NUM_CLASSES + 1)]
    cd = [array("i") for _ in range(NUM_CLASSES + 1)]
    for s in range(1, S + 1):
        k = cl[s]
        sids[k].append(s); pl[k].append(pts[s]); cd[k].append(crd[s])
    return [(sids[k], pl[k], cd[k]) for k in range(1, NUM_CLASSES + 1)]


# ---------------------------------------------------------------- output files
def fmt_gpa(g):
    return "%d.%02d" % (g // 100, g % 100)


def write_outputs(outdir, S, class_results, dist):
    """Write gpa.csv, ranks.csv, distribution.csv  (NOT timed)."""
    os.makedirs(outdir, exist_ok=True)
    gpa = array("i", bytes(4 * (S + 1)))
    for (ss, gg, rr) in class_results:
        for s, g in zip(ss, gg):
            gpa[s] = g
    with open(os.path.join(outdir, "gpa.csv"), "w") as f:
        f.write("student_id,gpa\n")
        f.write("".join("%d,%s\n" % (s, fmt_gpa(gpa[s])) for s in range(1, S + 1)))
    with open(os.path.join(outdir, "ranks.csv"), "w") as f:
        f.write("class_id,student_id,gpa,rank\n")
        for k, (ss, gg, rr) in enumerate(class_results, 1):
            f.write("".join("%d,%d,%s,%d\n" % (k, s, fmt_gpa(g), r) for s, g, r in zip(ss, gg, rr)))
    with open(os.path.join(outdir, "distribution.csv"), "w") as f:
        f.write("course_code,grade,count\n")
        for c in range(NUM_COURSES):
            for g in range(9):
                f.write("C%02d,%s,%d\n" % (c + 1, GRADES[g], dist[c * 9 + g]))


def median(xs):
    xs = sorted(xs)
    return xs[len(xs) // 2] if len(xs) % 2 else (xs[len(xs) // 2 - 1] + xs[len(xs) // 2]) / 2
