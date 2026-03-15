import pandas as pd
from pathlib import Path

html = Path.home()/"pqc_bench/data/supercop/results-kem.html"
out  = Path.home()/"pqc_bench/results/supercop_kem_tables"

out.mkdir(parents=True, exist_ok=True)

tables = pd.read_html(html)

print("tables_found:", len(tables))

for i, df in enumerate(tables):
    df.to_csv(out/f"kem_table_{i:02d}.csv", index=False)

print("wrote_to:", out)
