import pandas as pd
from pathlib import Path

base = Path.home()/"pqc_bench/results/supercop_kem_tables"

def load_two_col_table(path: Path, value_name: str) -> pd.DataFrame:
    df = pd.read_csv(path)

    # Expecting 2 columns like: ["Secret key", "Secret key.1"]
    if df.shape[1] != 2:
        raise ValueError(f"{path} expected 2 columns, got {df.shape[1]}")

    c0, c1 = df.columns[0], df.columns[1]

    # In your files, the first row is literally ["bytes", "system"]
    first0 = str(df.iloc[0, 0]).strip().lower()
    first1 = str(df.iloc[0, 1]).strip().lower()

    if first0 == "bytes":
        # Drop that fake header row
        df = df.iloc[1:].copy()

    # Now rename columns to meaningful names
    df = df.rename(columns={c0: value_name, c1: "algorithm"})

    # Convert bytes column to int (safe)
    df[value_name] = pd.to_numeric(df[value_name], errors="coerce").astype("Int64")
    df["algorithm"] = df["algorithm"].astype(str).str.strip()

    # Drop any junk rows
    df = df.dropna(subset=[value_name, "algorithm"])

    return df[["algorithm", value_name]]

sk = load_two_col_table(base/"kem_table_08.csv", "sk_bytes")
pk = load_two_col_table(base/"kem_table_09.csv", "pk_bytes")
ct = load_two_col_table(base/"kem_table_10.csv", "ct_bytes")
ss = load_two_col_table(base/"kem_table_11.csv", "ss_bytes")

merged = sk.merge(pk, on="algorithm", how="inner") \
           .merge(ct, on="algorithm", how="inner") \
           .merge(ss, on="algorithm", how="inner")

out = Path.home()/"pqc_bench/results/supercop_kem_sizes_merged.csv"
merged.to_csv(out, index=False)

print("Wrote:", out)
print("Rows:", len(merged))
print(merged.head(10).to_string(index=False))
