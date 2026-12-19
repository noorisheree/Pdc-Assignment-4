# Parallel Result Processing for the Examination Branch (CS-426, Assignment 4)

Language: Python 3.10+ (multiprocessing). Reg# 0235135 -> seed 235135, d = 5, N starts at 1,200,000.
Install helpers once: `pip install matplotlib psutil python-docx`

## Files
| file | purpose |
|---|---|
| gen_data.py | creates input.csv (seed = Reg# digits) |
| common.py | grade table, integer GPA, grading, ranking, output writers |
| serial.py | serial reference version (`--profile` = cProfile) |
| parallel.py | parallel version (`--workers p`, `--mem` = psutil memory sampling) |
| verify_decimal.py | independent check using `decimal` ROUND_HALF_UP |
| lock_experiment.py | shared counter + lock vs private counters |
| bench.py / charts.py / make_report.py | measurements, charts, Word report |

## Exact commands
```
python3 gen_data.py --n 4200000 --out input.csv        # use the final N from the size rule
python3 serial.py   --input input.csv --outdir out_serial --runs 5
python3 parallel.py --workers 1 --input input.csv --outdir out_par1 --runs 5
python3 parallel.py --workers 2 --input input.csv --outdir out_par2 --runs 5
python3 parallel.py --workers 4 --input input.csv --outdir out_par4 --runs 5
python3 parallel.py --workers 8 --input input.csv --outdir out_par8 --runs 5
for f in gpa ranks distribution; do diff out_serial/$f.csv out_par4/$f.csv; done   # no output = identical
python3 verify_decimal.py --input input.csv --outdir out_serial
python3 serial.py --input input.csv --profile                                       # cProfile
python3 parallel.py --workers 4 --input input.csv --outdir tmp --runs 2 --mem       # memory (psutil)
python3 lock_experiment.py --input input.csv --workers 4
```
Or everything at once (also applies the size rule and builds the report): `./run_all.sh`

input.csv is NOT stored in the repository; regenerate it with gen_data.py.
