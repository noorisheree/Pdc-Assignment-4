"""Generator: creates input.csv.  Seed = full Reg# digits (0235135 -> 235135).

usage: python3 gen_data.py --n 1200000 --out input.csv
"""
import argparse
import random
import common as C


def generate(n, out, seed=C.SEED):
    rnd = random.Random(seed)
    s_count = n // C.RECORDS_PER_STUDENT
    credit = {k: (k % 4) + 1 for k in range(1, C.NUM_COURSES + 1)}   # Ck -> (k mod 4)+1
    rows = []
    for sid in range(1, s_count + 1):
        k = rnd.randint(1, C.NUM_CLASSES)
        for c in rnd.sample(range(1, C.NUM_COURSES + 1), C.RECORDS_PER_STUDENT):
            rows.append("%d,%d,C%02d,%d,%d\n" % (sid, k, c, credit[c], rnd.randint(0, 100)))
    rnd.shuffle(rows)
    with open(out, "w") as f:
        f.write("student_id,class_id,course_code,credit_hours,marks\n")
        f.writelines(rows)
    return len(rows)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=C.N_START)
    ap.add_argument("--out", default="input.csv")
    a = ap.parse_args()
    print("wrote", generate(a.n, a.out), "records to", a.out, "(seed %d)" % C.SEED)
