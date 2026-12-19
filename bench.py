"""Benchmark driver.  Every number in the report comes from results.json written here.

python3 bench.py env | size | timing | check | profile | memory | locks | charts | all
(run each step alone, or `all`; steps re-use input.csv produced by `size`)
"""
import json
import os
import platform
import re
import subprocess
import sys
import time

import common as C

R = "results.json"
WORKERS = [1, 2, 4, 8]


def load():
    return json.load(open(R)) if os.path.exists(R) else {}


def save(d):
    json.dump(d, open(R, "w"), indent=2)


def sh(cmd):
    return subprocess.run(cmd, shell=True, capture_output=True, text=True)


def step_env(d):
    out = sh("lscpu").stdout
    g = lambda k: (re.search(r"^%s:\s+(.*)$" % re.escape(k), out, re.M) or [None, "?"])[1].strip()
    mem = sh("free -m").stdout.split("\n")[1].split()
    d["env"] = {"model": g("Model name"), "cpus": g("CPU(s)"), "threads_per_core": g("Thread(s) per core"),
                "cores_per_socket": g("Core(s) per socket"), "sockets": g("Socket(s)"),
                "nproc": sh("nproc").stdout.strip(), "ram_mb": mem[1], "python": platform.python_version(),
                "os": sh("lsb_release -ds 2>/dev/null || uname -sr").stdout.strip(), "lscpu": out}


def step_size(d):
    log, n = [], C.N_START
    while True:
        sh("python3 gen_data.py --n %d --out input.csv" % n)
        r = json.loads(sh("python3 serial.py --input input.csv --outdir out_size --runs 1").stdout)
        log.append({"n": n, "serial_time": r["median"]})
        print("N=%d serial=%.3fs" % (n, r["median"]), flush=True)
        if r["median"] >= 2.0:
            break
        n += C.N_STEP
    d["size_rule"] = log
    d["n"] = n


def step_timing(d):
    d["serial"] = json.loads(sh("python3 serial.py --input input.csv --outdir out_serial --runs 5").stdout)
    print("serial", d["serial"]["median"], flush=True)
    d["parallel"] = {}
    for p in WORKERS:
        r = json.loads(sh("python3 parallel.py --workers %d --input input.csv --outdir out_par%d --runs 5" % (p, p)).stdout)
        d["parallel"][str(p)] = r
        print("p=%d median=%.3f" % (p, r["median"]), flush=True)


def step_check(d):
    res = {}
    for p in WORKERS:
        for f in ("gpa.csv", "ranks.csv", "distribution.csv"):
            r = sh("diff out_serial/%s out_par%d/%s" % (f, p, f))
            res["p%d/%s" % (p, f)] = {"rc": r.returncode, "output": r.stdout[:200]}
    d["diff"] = res
    v = sh("python3 verify_decimal.py --input input.csv --outdir out_serial")
    d["decimal_check"] = v.stdout.strip()
    print(v.stdout)


def step_profile(d):
    out = sh("python3 serial.py --input input.csv --profile").stdout
    d["profile_text"] = out
    rows = []
    for line in out.splitlines():
        m = re.match(r"\s*(\d+(?:/\d+)?)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+(.*)$", line)
        if m:
            rows.append({"ncalls": m[1], "tottime": float(m[2]), "cumtime": float(m[4]), "func": m[6]})
    d["profile_rows"] = rows


def step_memory(d):
    m = {}
    s = sh("python3 serial.py --input input.csv --outdir out_mem --runs 1")
    m["serial"] = json.loads(s.stdout)["peak_rss_mb"]
    tv = sh("/usr/bin/time -v python3 serial.py --input input.csv --outdir out_mem --runs 1 2>&1 >/dev/null")
    mm = re.search(r"Maximum resident set size \(kbytes\): (\d+)", tv.stdout + tv.stderr)
    m["serial_time_v_mb"] = int(mm[1]) / 1024 if mm else None
    m["parallel"] = {}
    for p in WORKERS:
        r = json.loads(sh("python3 parallel.py --workers %d --input input.csv --outdir out_mem --runs 2 --mem" % p).stdout)
        m["parallel"][str(p)] = {k: r[k] for k in r if "rss" in k or "psutil" in k or "estimate" in k}
        print(p, m["parallel"][str(p)], flush=True)
    d["memory"] = m


def step_locks(d):
    d["locks"] = json.loads(sh("python3 lock_experiment.py --input input.csv --workers 4 --records 300000").stdout)
    print(d["locks"])


STEPS = {"env": step_env, "size": step_size, "timing": step_timing, "check": step_check,
         "profile": step_profile, "memory": step_memory, "locks": step_locks}

if __name__ == "__main__":
    which = sys.argv[1:] or ["all"]
    if which == ["all"]:
        which = ["env", "size", "timing", "check", "profile", "memory", "locks", "charts"]
    for w in which:
        d = load()
        if w == "charts":
            import charts; charts.make(d); continue
        t = time.time(); STEPS[w](d); save(d)
        print("[%s done in %.1fs]" % (w, time.time() - t), flush=True)
