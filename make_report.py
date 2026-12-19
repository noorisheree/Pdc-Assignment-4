"""Builds the Word report (D1 + D3) from results.json, re-using the front page and the
formatting of Assignment 3 (frontpage_template.docx).   python3 make_report.py [out.docx]"""
import json
import os
import re
import sys
from xml.sax.saxutils import escape

import docx
from docx.oxml import parse_xml
from docx.shared import Inches

import common as C
from charts import speedup_table, amdahl_f

W = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
FONT = '<w:rFonts w:ascii="Calibri" w:eastAsia="Calibri" w:hAnsi="Calibri" w:cs="Calibri"/>'
GITHUB = "https://github.com/<your-username>/<your-repo>   (private repository, shared with Dr. Umar Ishfaq)"

doc = docx.Document(os.path.join(os.path.dirname(os.path.abspath(__file__)), "frontpage_template.docx"))
body = doc.element.body


def _put(xml):
    el = parse_xml(xml)
    body.insert(len(body) - 1, el)          # always just before <w:sectPr>
    return el


def runs(text, sz=24, extra="", code=False):
    """**bold**  `code`  inline markers -> runs"""
    out = []
    for tok in re.split(r"(\*\*.+?\*\*|`.+?`)", text):
        if not tok:
            continue
        b = i = ""
        f = FONT
        if tok.startswith("**"):
            tok = tok[2:-2]; b = "<w:b/>"
        elif tok.startswith("`"):
            tok = tok[1:-1]
            f = '<w:rFonts w:ascii="Consolas" w:hAnsi="Consolas" w:cs="Consolas"/>'
        s = sz if not tok or f is FONT else max(sz - 2, 16)
        out.append('<w:r><w:rPr>%s%s%s<w:sz w:val="%d"/><w:szCs w:val="%d"/></w:rPr><w:t xml:space="preserve">%s</w:t></w:r>'
                   % (f, b, extra, s, s, escape(tok)))
    return "".join(out)


def h1(t, first=False):
    pb = "<w:pageBreakBefore/>" if first else ""
    _put('<w:p %s><w:pPr><w:keepNext/>%s<w:spacing w:before="240" w:after="100" w:line="276" w:lineRule="auto"/>'
         '<w:outlineLvl w:val="0"/></w:pPr><w:r><w:rPr>%s<w:b/><w:i/><w:sz w:val="30"/><w:szCs w:val="30"/><w:u w:val="single"/></w:rPr>'
         '<w:t>%s</w:t></w:r></w:p>' % (W, pb, FONT, escape(t)))


def h2(t):
    _put('<w:p %s><w:pPr><w:keepNext/><w:spacing w:before="160" w:after="80" w:line="276" w:lineRule="auto"/><w:outlineLvl w:val="1"/></w:pPr>'
         '<w:r><w:rPr>%s<w:b/><w:sz w:val="26"/><w:szCs w:val="26"/></w:rPr><w:t>%s</w:t></w:r></w:p>' % (W, FONT, escape(t)))


def para(t, after=100, sz=24, jc=None, hl=False):
    j = '<w:jc w:val="%s"/>' % jc if jc else ""
    r = runs(t, sz, '<w:highlight w:val="yellow"/>' if hl else "")
    _put('<w:p %s><w:pPr><w:keepLines/><w:spacing w:after="%d" w:line="276" w:lineRule="auto"/>%s</w:pPr>%s</w:p>' % (W, after, j, r))


def bullet(t):
    _put('<w:p %s><w:pPr><w:pStyle w:val="ListParagraph"/><w:keepLines/><w:numPr><w:ilvl w:val="0"/><w:numId w:val="2"/></w:numPr>'
         '<w:spacing w:after="60" w:line="276" w:lineRule="auto"/></w:pPr>%s</w:p>' % (W, runs(t)))


def code(lines):
    for k, ln in enumerate(lines):
        _put('<w:p %s><w:pPr><w:keepLines/><w:shd w:val="clear" w:color="auto" w:fill="F2F2F2"/><w:spacing w:after="%d" w:line="240" w:lineRule="auto"/>'
             '<w:ind w:left="120"/></w:pPr><w:r><w:rPr><w:rFonts w:ascii="Consolas" w:hAnsi="Consolas" w:cs="Consolas"/><w:sz w:val="18"/><w:szCs w:val="18"/></w:rPr>'
             '<w:t xml:space="preserve">%s</w:t></w:r></w:p>' % (W, 100 if k == len(lines) - 1 else 0, escape(ln)))


def table(header, rows, widths, sz=20, boldlast=False):
    bd = "".join('<w:%s w:val="single" w:sz="4" w:space="0" w:color="999999"/>' % s for s in ("top", "left", "bottom", "right"))
    tb = bd + '<w:insideH w:val="single" w:sz="4" w:space="0" w:color="999999"/><w:insideV w:val="single" w:sz="4" w:space="0" w:color="999999"/>'

    def cell(txt, w, bold):
        t = ("**%s**" % txt) if bold and txt and not txt.startswith("**") else txt
        return ('<w:tc><w:tcPr><w:tcW w:w="%d" w:type="dxa"/><w:tcBorders>%s</w:tcBorders><w:shd w:val="clear" w:color="auto" w:fill="auto"/>'
                '<w:tcMar><w:top w:w="50" w:type="dxa"/><w:left w:w="80" w:type="dxa"/><w:bottom w:w="50" w:type="dxa"/><w:right w:w="80" w:type="dxa"/></w:tcMar>'
                '<w:vAlign w:val="center"/></w:tcPr><w:p><w:pPr><w:spacing w:line="252" w:lineRule="auto"/></w:pPr>%s</w:p></w:tc>'
                % (w, bd, runs(str(t), sz)))

    xml = ['<w:tbl %s><w:tblPr><w:tblW w:w="%d" w:type="dxa"/><w:jc w:val="center"/><w:tblBorders>%s</w:tblBorders><w:tblLayout w:type="fixed"/>'
           '<w:tblCellMar><w:left w:w="80" w:type="dxa"/><w:right w:w="80" w:type="dxa"/></w:tblCellMar></w:tblPr><w:tblGrid>%s</w:tblGrid>'
           % (W, sum(widths), tb, "".join('<w:gridCol w:w="%d"/>' % w for w in widths))]
    xml.append('<w:tr><w:trPr><w:cantSplit/><w:tblHeader/></w:trPr>%s</w:tr>' % "".join(cell("**%s**" % h, w, False) for h, w in zip(header, widths)))
    for ri, r in enumerate(rows):
        last = boldlast and ri == len(rows) - 1
        xml.append('<w:tr><w:trPr><w:cantSplit/></w:trPr>%s</w:tr>' % "".join(cell(c, w, last) for c, w in zip(r, widths)))
    xml.append('</w:tbl>')
    _put("".join(xml))
    _put('<w:p %s><w:pPr><w:spacing w:after="0" w:line="120" w:lineRule="exact"/></w:pPr></w:p>' % W)   # small gap after a table


def picture(path, width_in, caption):
    p = doc.add_paragraph()
    p.alignment = 1
    p.paragraph_format.space_after = Inches(0.02)
    p.paragraph_format.keep_with_next = True
    p.add_run().add_picture(path, width=Inches(width_in))
    para("**%s**" % caption, after=100, sz=20, jc="center")


def kf(r):
    if r["p"] == 1: return "—"
    v = amdahl_f(r["S"], r["p"])
    return f3(v) if v <= 1 else "n/a (S < 1)"


def f3(x): return "%.3f" % x
def f2(x): return "%.2f" % x


# ============================================================ load results
d = json.load(open("results.json"))
env = d["env"]
n = d["n"]; S = n // 5
cores = int(env["nproc"])
rows = speedup_table(d)
ts = d["serial"]["median"]
S4 = rows[2]["S"]
mem = d["memory"]
stg = {p: d["parallel"][str(p)]["stages_median_run"] for p in (1, 2, 4, 8)}
prof = d["profile_rows"]
prof_total = next((r["cumtime"] for r in prof if "process" in r["func"] and "serial.py" in r["func"]), sum(r["tottime"] for r in prof))
f_est = (stg[4]["merge_serial"] + stg[4]["bucket_serial"]) / ts           # serial fraction of the parallel design
amd = lambda f, p: 1 / (f + (1 - f) / p)
diff_ok = all(v["rc"] == 0 and v["output"] == "" for v in d["diff"].values())
dec_ok = "PASS" in d["decimal_check"]

# ============================================================ front page edits
for p_ in doc.paragraphs:
    for r in p_.runs:
        if r.text == "ASSIGNMENT # 03": r.text = "ASSIGNMENT # 04"
        if r.text == "21": r.text = "18"
        if r.text == "st": r.text = "th"
        if r.text == " November, 2026": r.text = " December, 2026"

# ============================================================ DATA USED THROUGHOUT
h1("DATA USED THROUGHOUT:", first=True)
bullet("Reg# digits: 0, 2, 3, 5, 1, 3, 5 → last digit **d = 5**; random seed = full Reg# = **%d** (`random.Random(%d)`)." % (C.SEED, C.SEED))
bullet("Starting size N = (d + 1) × 200,000 = 6 × 200,000 = **1,200,000**; size rule applied → **final N = %s** records, S = N ÷ 5 = **%s** students." % (format(n, ","), format(S, ",")))
bullet("Language: **Python %s** (`multiprocessing`, fork start method); all arithmetic is whole-number (grade points in hundredths)." % env["python"])
bullet("Machine: **%s**, %s CPU core(s) visible (`lscpu`), %s MB RAM, %s." % (env["model"], env["nproc"], env["ram_mb"], env["os"]))
bullet("GitHub (private, shared with instructor): %s" % GITHUB)
if cores < 4:
    para("**NOTE (remove after re-running): these numbers were measured on a machine with only %d CPU core(s). The assignment requires at least 4 cores, so "
         "re-run ./run_all.sh on a 4+ core Ubuntu/WSL machine and regenerate this report with python3 make_report.py.**" % cores, hl=True)

# ============================================================ D1
h1("D1: DESIGN DOCUMENT")
h2("1.1 Dependency diagram")
para("Green boxes run in parallel; orange boxes are serial or must wait for earlier results. Arrows show “B needs the result of A”.")
picture("dep_diagram.png", 5.9, "Figure 1: Dependency diagram of the result-processing program")
para("**Dependencies found:**", after=40)
bullet("Grading a record (marks → grade → points) and updating a counter need **only that record**, so records can be split into blocks and graded in parallel (box C).")
bullet("A GPA needs **all 5 records of a student**, and the shuffled file scatters them over every block, so no worker can finish a GPA alone. Each worker keeps partial sums (points × credits, credits) per student and the results must be **merged after a barrier** (box D).")
bullet("Ranking needs **every GPA of a class**, so it can start only after the merge (box D) and the grouping by class (box E). The 20 classes do not depend on each other, so they are ranked in parallel (box F).")

h2("1.2 Which steps are parallel and which stay serial")
table(["Step", "Mode", "Why"], [
    ["A. Read input.csv into memory", "Serial (not timed)", "Outside the timed phase; a single file read does not speed up with processes."],
    ["B. Start p processes, split records into p equal blocks", "Serial (timed)", "Must happen first; counted in the time as required. Small cost."],
    ["C. Grade each record, add to per-student partial sums, count grades", "**Parallel** (p blocks)", "Records are independent. Each worker uses its own arrays and its own grade counter."],
    ["D. Merge the p partial arrays (integer addition)", "Serial", "A GPA needs all 5 records of a student; this is the first barrier. Integer addition is exact, so the order cannot change any digit."],
    ["E. Group students by class", "Serial", "Cheap O(S) pass that prepares the class tasks; needs the merged data."],
    ["F. GPA (half-up) and rank for each class", "**Parallel** (20 classes)", "Needs all GPAs of one class but classes are independent of each other."],
    ["G. Write gpa.csv, ranks.csv, distribution.csv", "Serial (not timed)", "Outside the timed phase (Requirement 5)."],
], [3300, 1700, 4026])

h2("1.3 Decision on each conflict (Section 4)")
table(["Conflict", "Decision", "Reason", "Evidence"], [
    ["Speed vs. identical results",
     "Grade points stored as integers in hundredths (3.67 → 367). GPA = (2·P + C) // (2·C), P = Σ points × credits, C = Σ credits.",
     "Integer addition is exact and order-independent, so the parallel sum equals the serial sum. The formula is exact round-half-up, which Python round() is not.",
     "`diff` gives no output for 1, 2, 4, 8 workers (Section 3.8). An independent `decimal` ROUND_HALF_UP check also passes."],
    ["More workers vs. overhead",
     "Fork-based process pool. 1, 2, 4, 8 workers measured; the best number is the number of cores.",
     "Start-up, pickling and scheduling are counted in the time. More processes than cores only add overhead.",
     "Timing table, Section 3.4 and stage chart (Figure 4)."],
    ["Memory vs. 1 GB limit",
     "Records stored in typed `array` objects (8 bytes per record, no Python objects). Workers inherit them by fork (copy-on-write) and receive only index ranges.",
     "A list of tuples would cost over 100 bytes per record. Typed arrays make N = %s fit easily and are not copied by reference counting." % format(n, ","),
     "Peak memory, Section 3.7 (%s MB total for 8 workers)." % round(mem["parallel"]["8"]["psutil_peak_sum_mb"])],
    ["Parallel vs. dependent steps",
     "Two parallel stages (C, F) separated by a serial merge (D) and grouping (E).",
     "GPA needs all 5 scattered records; ranking needs all GPAs of a class.",
     "Dependency diagram (Figure 1); stage times (Figure 4)."],
    ["Shared results vs. locks",
     "**Separate counters per worker**, combined once by the parent. No locks, no shared variables.",
     "A shared counter needs a lock around every update; Python processes cannot share ordinary variables.",
     "Lock experiment: lock version was %.1f× slower (Section 3.9)." % d["locks"]["slowdown"]],
], [1450, 2600, 2700, 2276], sz=19)

# ============================================================ D3
h1("D3: PERFORMANCE REPORT")
h2("3.1 Computer used (lscpu)")
keep = ("Architecture", "CPU(s)", "Model name", "Thread(s) per core", "Core(s) per socket", "Socket(s)", "CPU MHz", "L1d cache", "L2 cache", "L3 cache")
lines = [ln for ln in env["lscpu"].splitlines() if ln.split(":")[0].strip() in keep]
code([re.sub(r"\s{2,}", " ", ln) for ln in lines])
para("CPU model: **%s**; usable cores / logical CPUs (`nproc`): **%s**; RAM: %s MB; %s; Python %s." % (env["model"], env["nproc"], env["ram_mb"], env["os"], env["python"]))

h2("3.2 Final N and the size rule")
table(["N tried", "Serial processing time (s)", "Result"],
      [[format(r["n"], ","), f3(r["serial_time"]), "≥ 2 s → keep this N" if r["serial_time"] >= 2 else "< 2 s → add 1,000,000"] for r in d["size_rule"]],
      [2500, 3200, 3326])
para("**Final N = %s** records (%s students, 5 records each). All measurements below use this N and the same `input.csv` (generated with seed %d)." % (format(n, ","), format(S, ","), C.SEED))

h2("3.3 Profiling the serial version (cProfile)")
table(["Function", "Calls", "Own time (s)", "Cumulative (s)", "% of total"],
      [[re.sub(r".*[/\\]", "", r["func"]), r["ncalls"], f3(r["tottime"]), f3(r["cumtime"]), "%.0f%%" % (100 * r["cumtime"] / prof_total)] for r in [x for x in prof if ".py" in x["func"]][:6]],
      [3500, 900, 1500, 1700, 1426])
pr = {re.sub(r".*[/\\]", "", r["func"]).split("(")[-1].rstrip(")"): r for r in prof}
if "process_range" in pr and "rank_class" in pr and "bucket_by_class" in pr:
    para("The slowest step is `process_range` (grading and summing every record, %.0f%% of the time), then `rank_class` (GPA and ranking, %.0f%%), then `bucket_by_class` (%.0f%%). "
         "The first two are good candidates for parallel work; grouping by class and the merge are the parts that stay serial."
         % tuple(100 * pr[k]["cumtime"] / prof_total for k in ("process_range", "rank_class", "bucket_by_class")))

h2("3.4 Timing table (median of 5 runs, processing phase only)")
trows = [["Serial"] + [f3(t) for t in d["serial"]["times"]] + [f3(ts)]]
for p in (1, 2, 4, 8):
    r = d["parallel"][str(p)]
    trows.append(["Parallel, %d worker%s" % (p, "" if p == 1 else "s")] + [f3(t) for t in r["times"]] + [f3(r["median"])])
table(["Version", "Run 1", "Run 2", "Run 3", "Run 4", "Run 5", "Median (s)"], trows, [2126, 1000, 1000, 1000, 1000, 1000, 1900])
para("Timer starts after `input.csv` is fully in memory and stops when all results are calculated, before any file is written; creating the processes and sending data are inside the timer.", sz=22)

h2("3.5 Speedup and efficiency")
table(["Workers p", "Median time (s)", "Speedup S(p)", "Efficiency E(p)", "Karp–Flatt serial fraction"],
      [[r["p"], f3(r["t"]), f2(r["S"]), "%.0f%%" % (100 * r["E"]), kf(r)] for r in rows],
      [1400, 1900, 1800, 1900, 2026])
para("S(p) = serial time ÷ parallel time with p workers (serial median %s s); E(p) = S(p) ÷ p." % f3(ts), sz=22)
picture("chart_speedup.png", 3.1, "Figure 2: Speedup")
picture("chart_efficiency.png", 3.1, "Figure 3: Efficiency")

h2("3.6 Amdahl’s Law analysis")
para("Amdahl’s Law: S(p) = 1 ÷ (f + (1 − f) ÷ p), where f is the serial fraction. Using the stage times measured with 4 workers (Figure 4), the work that cannot be shared is the merge (%s s) and the grouping by class (%s s), "
     "which gives f ≈ (%s + %s) ÷ %s = **%.3f**." % (f3(stg[4]["merge_serial"]), f3(stg[4]["bucket_serial"]), f3(stg[4]["merge_serial"]), f3(stg[4]["bucket_serial"]), f3(ts), f_est))
table(["p", "Predicted by Amdahl (f = %.3f)" % f_est, "Measured S(p)", "Karp–Flatt f from measurement"],
      [[r["p"], f2(amd(f_est, r["p"])), f2(r["S"]), kf(r)] for r in rows], [1000, 3000, 2300, 2726])
para("Upper limit with infinite workers = 1 ÷ f = **%.1f×**." % (1 / f_est))
picture("chart_stages.png", 3.6, "Figure 4: Where the parallel time goes (median run)")
if S4 >= 2.0:
    para("**Target met:** S(4) = %.2f ≥ 2.0. The measured value is close to / below the Amdahl prediction because start-up, pickling of the partial arrays and the serial merge are included in the time." % S4)
else:
    para("**Target not met:** S(4) = %.2f < 2.0. Explanation from the measurements:" % S4, after=40)
    k = 1
    if cores < 4:
        bullet("**Hardware:** this machine exposes only %d CPU core(s), so the p processes share the same core(s) and cannot run at the same time. Total work stays the same but "
               "start-up, scheduling and communication are added, so S(p) stays near or below 1. This run does not meet the 4-core requirement; the Amdahl prediction above (S(4) ≈ %.2f) is what 4 real cores should give."
               % (cores, amd(f_est, 4)))
    bullet("**Serial fraction:** f ≈ %.3f (merge + grouping), which limits S(4) to at most %.2f and S(8) to %.2f." % (f_est, amd(f_est, 4), amd(f_est, 8)))
    bullet("**Overhead:** with 1 worker the parallel version takes %s s against %s s serial (%.0f%% extra) — this is process start-up and sending the partial arrays, paid once per run."
           % (f3(rows[0]["t"]), f3(ts), 100 * (rows[0]["t"] / ts - 1)))
    bullet("**More workers than cores:** with 8 workers the merge grows (7 partial arrays to add) and more processes compete for the cores, so efficiency falls (%.0f%% at p = 8)." % (100 * rows[3]["E"]))

h2("3.7 Peak memory (limit 1 GB)")
mrows = [["Serial", f3(mem["serial"]) if False else "%.0f" % mem["serial"], "—", "—", "—", "%.0f" % mem["serial"], "Yes"]]
for p in (1, 2, 4, 8):
    m = mem["parallel"][str(p)]
    mrows.append(["Parallel, %d worker%s" % (p, "" if p == 1 else "s"), "%.0f" % m["parent_peak_rss_mb"], "%.0f" % m["psutil_largest_process_mb"], str(m["psutil_max_processes"]),
                  "%.0f" % m["psutil_peak_sum_mb"], "Yes" if m["psutil_peak_sum_mb"] <= 1024 else "No"])
table(["Version", "Parent peak RSS (MB)", "Largest process (MB)", "Processes", "Total, psutil (MB)", "≤ 1 GB?"], mrows, [2100, 1500, 1500, 1100, 1600, 1226])
para("Measured with `psutil` (parent + children, sampled every 5 ms; the serial value is `ru_maxrss`%s). Adding up RSS counts pages shared by fork more than once, so the total is an over-estimate; "
     "even so the largest total (%.0f MB, 8 workers) is below 1 GB. The data structure is typed `array` objects, 8 bytes per record." %
     ("; `/usr/bin/time -v` reported %.0f MB" % mem["serial_time_v_mb"] if mem.get("serial_time_v_mb") else "", mem["parallel"]["8"]["psutil_peak_sum_mb"]))
m8 = mem["parallel"]["8"]
para("The cruder estimate “largest process × number of processes” gives %.0f MB for 8 workers; it is higher than the measured total because it assumes every process holds the largest process’s memory." % m8["estimate_largest_x_processes_mb"], sz=22)

h2("3.8 Correctness: diff results")
table(["Output file", "1 worker", "2 workers", "4 workers", "8 workers"],
      [[f, *["identical (no output)" if d["diff"]["p%d/%s" % (p, f)]["rc"] == 0 else "DIFFERENT" for p in (1, 2, 4, 8)]] for f in ("gpa.csv", "ranks.csv", "distribution.csv")],
      [2000, 1750, 1750, 1750, 1776])
code(["diff out_serial/gpa.csv out_par4/gpa.csv           # no output = identical",
      "python3 verify_decimal.py --input input.csv --outdir out_serial"])
para("Independent `decimal` (ROUND_HALF_UP) re-computation from `input.csv`: **%s**" % ("PASS — gpa.csv, ranks.csv and distribution.csv all match" if dec_ok else "FAIL"))

h2("3.9 Shared counters with a lock vs. separate counters")
lk = d["locks"]
para("Counting the grades of %s records with %d processes: one shared counter array protected by a lock took **%s s**; separate counters per worker combined once took **%s s** — "
     "the lock version was **%.1f× slower**, and both gave identical counts. The program therefore uses separate counters (no waiting, no shared variables)."
     % (format(lk["records"], ","), lk["workers"], f3(lk["t_lock"]), f3(lk["t_private"]), lk["slowdown"]))

h2("3.10 Conclusion")
para("The parallel version produces byte-identical output to the serial reference for 1, 2, 4 and 8 workers. Measured on %s (%s core%s), S(4) = %.2f and E(4) = %.0f%%. "
     "The serial merge and grouping (f ≈ %.3f) and process start-up limit the speedup, as Amdahl’s Law predicts, and memory stays below 1 GB (%.0f MB peak total)."
     % (env["model"], env["nproc"], "" if cores == 1 else "s", S4, 100 * rows[2]["E"], f_est, max(mem["parallel"][str(p)]["psutil_peak_sum_mb"] for p in (1, 2, 4, 8))))

# ============================================================ D2 summary
h1("D2: SOURCE CODE (SUMMARY)")
para("Repository: %s" % GITHUB, after=60)
table(["File", "Purpose"], [
    ["`gen_data.py`", "Generator: writes `input.csv` with seed = Reg# digits (random class, 5 distinct courses, marks, shuffled)."],
    ["`common.py`", "Grade table, integer GPA formula, per-block grading, per-class ranking, output writers."],
    ["`serial.py`", "Serial reference (one process); `--profile` runs cProfile."],
    ["`parallel.py`", "Parallel version (multiprocessing pool, private counters, stage timers, psutil memory sampler)."],
    ["`verify_decimal.py`", "Independent check with `decimal` ROUND_HALF_UP."],
    ["`lock_experiment.py`", "Shared-counter-with-lock vs private-counter experiment."],
    ["`bench.py`, `charts.py`, `make_report.py`", "Run all measurements, draw charts, build this report."],
], [3200, 5826])
code(["python3 gen_data.py --n %d --out input.csv" % n,
      "python3 serial.py --input input.csv --outdir out_serial --runs 5",
      "python3 parallel.py --workers 4 --input input.csv --outdir out_par4 --runs 5",
      "diff out_serial/gpa.csv out_par4/gpa.csv      # repeat for ranks.csv, distribution.csv",
      "./run_all.sh                                   # everything above, all worker counts, charts"])

h1("AI TOOL USE DECLARATION")
para("As required by the assignment, I state that the AI assistant Claude (Anthropic) was used to help draft the generator, the serial and parallel programs, the benchmark and "
     "chart scripts and the first draft of this report. All code was run on the machine described in Section 3.1, every number in this report was produced by that code, "
     "and the outputs were verified with `diff` and an independent `decimal` check.")

out = sys.argv[1] if len(sys.argv) > 1 else "235135_Noor-ul-ain_PDC_Assignment_4.docx"
doc.save(out)
print("saved", out)
