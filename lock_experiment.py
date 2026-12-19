"""Shared counters with a lock  vs  private counters merged at the end.

Counts the grade distribution of the first M records with p processes.
(a) shared multiprocessing.Array + lock, one lock acquire per record
(b) private counter per worker, combined once by the parent  <- method used in parallel.py
usage: python3 lock_experiment.py --workers 4 --records 300000
"""
import argparse
import json
import multiprocessing as mp
import time
from array import array

import common as C

DATA = None; SHARED = None; LOCK = None


def with_lock(rng):
    lut, co, mk = C.GRADE_OF_MARK, DATA.course, DATA.marks
    for i in range(rng[0], rng[1]):
        with LOCK:                                   # every update waits for the lock
            SHARED[co[i] * 9 + lut[mk[i]]] += 1


def private(rng):
    lut = C.GRADE_OF_MARK
    d = array("i", bytes(4 * 360))
    for co, m in zip(DATA.course[rng[0]:rng[1]], DATA.marks[rng[0]:rng[1]]):
        d[co * 9 + lut[m]] += 1
    return d


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", default="input.csv"); ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--records", type=int, default=300000)
    a = ap.parse_args()
    DATA = C.load_input(a.input)
    m, p = min(a.records, DATA.n), a.workers
    step = -(-m // p)
    ranges = [(i, min(i + step, m)) for i in range(0, m, step)]
    ctx = mp.get_context("fork")
    LOCK = ctx.Lock(); SHARED = ctx.RawArray("i", 360)

    t = time.perf_counter()
    with ctx.Pool(p) as pool:
        pool.map(with_lock, ranges, chunksize=1)
    t_lock = time.perf_counter() - t

    t = time.perf_counter()
    with ctx.Pool(p) as pool:
        parts = pool.map(private, ranges, chunksize=1)
    total = [sum(x) for x in zip(*parts)]
    t_priv = time.perf_counter() - t
    assert total == list(SHARED), "counters differ!"
    print(json.dumps({"records": m, "workers": p, "t_lock": t_lock, "t_private": t_priv,
                      "slowdown": t_lock / t_priv, "same_counts": True}))
