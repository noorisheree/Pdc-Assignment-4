"""PARALLEL version (Python multiprocessing, p worker processes).

usage: python3 parallel.py --workers 4 --input input.csv --outdir out_par4 --runs 5 [--mem]

Design (see report D1):
  stage 1  data-parallel : p workers grade a contiguous block of records each and keep
                           PRIVATE per-student partial sums and a PRIVATE grade counter.
  stage 2  serial merge  : parent adds the p partial arrays (integer addition -> exact).
  stage 3  parallel      : the 20 classes are ranked by the workers (needs ALL GPAs of a class).
Timer includes creating the processes and sending/receiving data; it starts after
input.csv is in memory and stops before any file is written.
"""
import argparse
import json
import multiprocessing as mp
import resource
import threading
import time
from array import array
from operator import add

import common as C

DATA = None                      # inherited by the forked workers (copy-on-write, never written)


def _stage1(rng):
    return C.process_range(DATA, rng[0], rng[1])


def _stage3(bucket):
    return C.rank_class(*bucket)


def process(data, p, stage_times=None):
    global DATA
    DATA = data
    t0 = time.perf_counter()
    pool = mp.get_context("fork").Pool(p)                        # process start-up is timed
    step = -(-data.n // p)
    ranges = [(i, min(i + step, data.n)) for i in range(0, data.n, step)]
    parts = pool.map(_stage1, ranges, chunksize=1)               # stage 1 (parallel)
    t1 = time.perf_counter()

    pts, crd, cl, dist = parts[0]                                # stage 2 (serial merge)
    for q in parts[1:]:
        pts = array("i", map(add, pts, q[0]))
        crd = array("i", map(add, crd, q[1]))
        cl = array("b", map(max, cl, q[2]))
        dist = array("i", map(add, dist, q[3]))
    t2 = time.perf_counter()

    buckets = C.bucket_by_class(data.s, pts, crd, cl)            # serial O(S) grouping
    t3 = time.perf_counter()
    class_results = pool.map(_stage3, buckets, chunksize=1)      # stage 3 (parallel over classes)
    pool.close(); pool.join()
    t4 = time.perf_counter()
    if stage_times is not None:
        stage_times.append({"stage1_parallel": t1 - t0, "merge_serial": t2 - t1,
                            "bucket_serial": t3 - t2, "rank_parallel": t4 - t3, "total": t4 - t0})
    return class_results, dist


class MemSampler(threading.Thread):
    """Samples RSS of the parent + all children every 5 ms (psutil)."""
    def __init__(self):
        super().__init__(daemon=True)
        import psutil
        self.ps = psutil; self.me = psutil.Process(); self.stop = False
        self.peak_sum = 0; self.peak_one = 0; self.peak_nproc = 1

    def run(self):
        while not self.stop:
            try:
                procs = [self.me] + self.me.children(recursive=True)
                rss = [q.memory_info().rss for q in procs]
                self.peak_sum = max(self.peak_sum, sum(rss))
                self.peak_one = max(self.peak_one, max(rss))
                self.peak_nproc = max(self.peak_nproc, len(procs))
            except Exception:
                pass
            time.sleep(0.005)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, required=True)
    ap.add_argument("--input", default="input.csv")
    ap.add_argument("--outdir", default="out_par")
    ap.add_argument("--runs", type=int, default=5)
    ap.add_argument("--mem", action="store_true", help="also sample memory with psutil")
    a = ap.parse_args()

    data = C.load_input(a.input)                                 # NOT timed
    sampler = None
    if a.mem:
        sampler = MemSampler(); sampler.start()
    times, stages = [], []
    class_results = dist = None
    for _ in range(a.runs):
        class_results = dist = None          # free the previous run's results first
        t0 = time.perf_counter()
        class_results, dist = process(data, a.workers, stages)
        times.append(time.perf_counter() - t0)
    if sampler:
        sampler.stop = True; sampler.join()
    C.write_outputs(a.outdir, data.s, class_results, dist)       # NOT timed
    med = C.median(times)
    mid_stage = sorted(stages, key=lambda d: d["total"])[len(stages) // 2]
    res = {"mode": "parallel", "workers": a.workers, "n": data.n, "times": times,
           "median": med, "stages_median_run": mid_stage,
           "parent_peak_rss_mb": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024,
           "largest_child_rss_mb": resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss / 1024}
    if sampler:
        res["psutil_peak_sum_mb"] = sampler.peak_sum / 2**20
        res["psutil_largest_process_mb"] = sampler.peak_one / 2**20
        res["psutil_max_processes"] = sampler.peak_nproc
        res["estimate_largest_x_processes_mb"] = sampler.peak_one / 2**20 * sampler.peak_nproc
    print(json.dumps(res))
