"""SERIAL reference version (one process, one thread).

usage: python3 serial.py --input input.csv --outdir out_serial --runs 5 [--profile]
Timer: starts AFTER input.csv is fully in memory, stops when all results are
calculated and BEFORE any output file is written.
"""
import argparse
import json
import resource
import time
import common as C


def process(data):
    pts, crd, cl, dist = C.process_range(data, 0, data.n)            # stage 1: grade + sums
    buckets = C.bucket_by_class(data.s, pts, crd, cl)                # group students by class
    class_results = [C.rank_class(*b) for b in buckets]              # stage 3: GPA + rank
    return class_results, dist


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", default="input.csv")
    ap.add_argument("--outdir", default="out_serial")
    ap.add_argument("--runs", type=int, default=5)
    ap.add_argument("--profile", action="store_true")
    a = ap.parse_args()

    data = C.load_input(a.input)                                      # NOT timed
    if a.profile:
        import cProfile, pstats
        pr = cProfile.Profile()
        pr.enable(); process(data); pr.disable()
        pstats.Stats(pr).sort_stats("cumulative").print_stats(12)
        raise SystemExit

    times = []
    class_results = dist = None
    for _ in range(a.runs):
        class_results = dist = None          # free the previous run's results first
        t0 = time.perf_counter()
        class_results, dist = process(data)
        times.append(time.perf_counter() - t0)
    C.write_outputs(a.outdir, data.s, class_results, dist)           # NOT timed
    peak_mb = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
    print(json.dumps({"mode": "serial", "n": data.n, "times": times,
                      "median": C.median(times), "peak_rss_mb": peak_mb}))
