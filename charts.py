"""Charts + dependency diagram (matplotlib).  Reads results.json."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

PAR = "#2e7d32"; SER = "#ef6c00"; BLUE = "#1f5fa8"


def speedup_table(d):
    ts = d["serial"]["median"]
    rows = []
    for p in (1, 2, 4, 8):
        tp = d["parallel"][str(p)]["median"]
        s = ts / tp
        rows.append({"p": p, "t": tp, "S": s, "E": s / p})
    return rows


def amdahl_f(S, p):
    """serial fraction implied by a measured speedup: S = 1/(f + (1-f)/p)"""
    return (1 / S - 1 / p) / (1 - 1 / p) if p > 1 else None


def diagram(path="dep_diagram.png"):
    fig, ax = plt.subplots(figsize=(10, 7.0))
    ax.set_xlim(0, 10); ax.set_ylim(0, 7.0); ax.axis("off")

    def box(x, y, w, h, text, color, fs=8.5):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.03,rounding_size=0.08",
                                    fc=color, ec="black", lw=1))
        ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=fs, color="white", fontweight="bold")

    def arrow(x1, y1, x2, y2):
        ax.annotate("", xy=(x2, y2), xytext=(x1, y1), arrowprops=dict(arrowstyle="-|>", lw=1.2))

    box(2.7, 5.75, 4.6, 0.65, "A. Read input.csv into memory (serial, NOT timed)", SER)
    box(2.7, 4.85, 4.6, 0.65, "B. Start p processes + split records into p blocks", SER)
    arrow(5, 5.75, 5, 5.5)
    xs = [0.3, 2.9, 5.5, 8.1]
    labels = ["Worker 1\nblock 1", "Worker 2\nblock 2", "Worker 3..p-1\nblocks 3..p-1", "Worker p\nblock p"]
    for x, t in zip(xs, labels):
        box(x, 3.45, 1.6, 0.95, "C. " + t + "\ngrade, partial sums,\nprivate counters", PAR, 7.2)
        arrow(5, 4.85, x + 0.8, 4.4)
    box(2.2, 2.35, 5.6, 0.7, "D. Merge partial results (serial): GPA needs ALL 5 records", SER)
    for x in xs:
        arrow(x + 0.8, 3.45, 5, 3.05)
    box(2.7, 1.5, 4.6, 0.55, "E. Group students by class (serial, O(S))", SER)
    arrow(5, 2.35, 5, 2.05)
    xs2 = [0.3, 2.9, 5.5, 8.1]
    labels2 = ["Class 1", "Class 2", "Classes 3-19", "Class 20"]
    for x, t in zip(xs2, labels2):
        box(x, 0.35, 1.6, 0.65, "F. " + t + "\nGPA + rank", PAR, 7.8)
        arrow(5, 1.5, x + 0.8, 1.0)
    ax.text(0.3, 2.6, "barrier: wait for\nALL workers", fontsize=7.5, ha="left", color="#444")
    ax.text(0.3, 1.55, "barrier: ranking needs\nall GPAs of a class", fontsize=7.5, ha="left", color="#444")
    ax.text(0.1, 0.05, "Then (serial, NOT timed): G. write gpa.csv, ranks.csv, distribution.csv", fontsize=8)
    ax.add_patch(plt.Rectangle((0.1, 6.75), 0.25, 0.18, fc=PAR)); ax.text(0.42, 6.75, "runs in parallel", fontsize=8)
    ax.add_patch(plt.Rectangle((1.9, 6.75), 0.25, 0.18, fc=SER)); ax.text(2.22, 6.75, "serial / must wait", fontsize=8)
    fig.savefig(path, dpi=200, bbox_inches="tight"); plt.close(fig)


def make(d):
    diagram()
    rows = speedup_table(d)
    ps = [r["p"] for r in rows]
    cores = int(d["env"]["nproc"])
    fig, ax = plt.subplots(figsize=(6, 4))
    ax.plot(ps, [r["S"] for r in rows], "o-", color=BLUE, label="measured S(p)")
    ax.plot(ps, ps, "--", color="gray", label="ideal S(p) = p")
    ax.axhline(2.0, color="red", ls=":", label="target S(4) = 2.0")
    ax.set_xticks(ps); ax.set_xlabel("workers (p)"); ax.set_ylabel("speedup"); ax.set_title("Speedup (%d cores)" % cores)
    ax.grid(alpha=.3); ax.legend(); fig.tight_layout(); fig.savefig("chart_speedup.png", dpi=200); plt.close(fig)

    fig, ax = plt.subplots(figsize=(6, 4))
    ax.plot(ps, [r["E"] for r in rows], "s-", color=PAR, label="measured E(p)")
    ax.axhline(1.0, ls="--", color="gray", label="ideal E = 1")
    ax.set_xticks(ps); ax.set_xlabel("workers (p)"); ax.set_ylabel("efficiency"); ax.set_ylim(0, 1.15)
    ax.set_title("Efficiency (%d cores)" % cores); ax.grid(alpha=.3); ax.legend()
    fig.tight_layout(); fig.savefig("chart_efficiency.png", dpi=200); plt.close(fig)

    fig, ax = plt.subplots(figsize=(6.4, 4))
    keys = [("stage1_parallel", "stage 1 + start-up (parallel)", PAR), ("merge_serial", "merge (serial)", SER),
            ("bucket_serial", "group by class (serial)", "#c62828"), ("rank_parallel", "rank per class (parallel)", "#6a1b9a")]
    bottom = [0] * len(ps)
    for k, lab, col in keys:
        v = [d["parallel"][str(p)]["stages_median_run"][k] for p in ps]
        ax.bar([str(p) for p in ps], v, bottom=bottom, label=lab, color=col)
        bottom = [b + x for b, x in zip(bottom, v)]
    ax.axhline(d["serial"]["median"], color="black", ls="--", label="serial total")
    ax.set_xlabel("workers (p)"); ax.set_ylabel("seconds"); ax.set_title("Where the parallel time goes")
    ax.legend(fontsize=7); fig.tight_layout(); fig.savefig("chart_stages.png", dpi=200); plt.close(fig)
    print("charts written")
