#!/usr/bin/env python3
import re
import time
import pathlib
import argparse
from io import StringIO
from urllib.parse import urljoin, urlparse

import requests
import pandas as pd
from bs4 import BeautifulSoup


BASE = "https://bench.cr.yp.to/"
INDEX = urljoin(BASE, "results-kem.html")


# -------------------------
# Table header normalization
# -------------------------

def normalize_df_headers(df: pd.DataFrame) -> pd.DataFrame:
    """
    Normalize headers so SUPERCOP quantile tables become usable.

    Handles:
    - MultiIndex columns (keep last level)
    - header row treated as first data row (promote if it contains 'system')
    """
    out = df.copy()

    if isinstance(out.columns, pd.MultiIndex):
        out.columns = [str(t[-1]).strip() for t in out.columns]

    out.columns = [str(c).strip() for c in out.columns]
    cols_l = [c.lower() for c in out.columns]

    if "system" not in cols_l and len(out) > 0:
        first_row = [str(x).strip() for x in out.iloc[0].tolist()]
        first_l = [x.lower() for x in first_row]
        if "system" in first_l:
            out = out.iloc[1:].copy()
            out.columns = [str(c).strip() for c in first_row]

    out.columns = [str(c).strip() for c in out.columns]
    return out


def looks_like_quantile_table(df: pd.DataFrame) -> bool:
    cols = [str(c).strip().lower().replace(" ", "") for c in df.columns]
    has_system = any(c == "system" or "system" in c for c in cols)

    def has_q(q: int) -> bool:
        qstr = str(q)
        for c in cols:
            if c == qstr or c == f"{qstr}%" or c.startswith(f"{qstr}%") or c.startswith(qstr):
                return True
        return False

    return has_system and has_q(25) and has_q(50) and has_q(75)


def pick_col(df: pd.DataFrame, want):
    cols = [str(c).strip() for c in df.columns]
    cols_l = [c.lower().replace(" ", "") for c in cols]

    if want == "system":
        for c, cl in zip(cols, cols_l):
            if cl == "system" or "system" in cl:
                return c
        return None

    q = str(want)
    for c, cl in zip(cols, cols_l):
        if cl == q or cl == f"{q}%" or cl.startswith(f"{q}%") or cl.startswith(q):
            return c
    return None


def clean_cycles_series(s: pd.Series) -> pd.Series:
    s2 = s.astype(str)
    s2 = s2.str.replace("?", "", regex=False)
    s2 = s2.str.replace(",", "", regex=False)
    s2 = s2.str.strip()
    return pd.to_numeric(s2, errors="coerce")


# -------------------------
# Page parsing
# -------------------------

def extract_device_label(soup: BeautifulSoup) -> str:
    h = soup.find(["h1", "h2"])
    if h:
        txt = h.get_text(" ", strip=True)
        if "Measurements of key-encapsulation mechanisms on one machine" in txt and ":" in txt:
            return txt.split(":", 1)[1].strip()

    node = soup.find(string=re.compile(r"Measurements of key-encapsulation mechanisms on one machine", re.I))
    if node:
        txt = str(node).strip()
        if ":" in txt:
            return txt.split(":", 1)[1].strip()

    return ""


def extract_device_id(url: str) -> str:
    path = urlparse(url).path
    name = path.split("/")[-1]
    return name.replace(".html", "")


# -------------------------
# Operation detection (FIXED)
# -------------------------

_RE_KEYGEN = re.compile(r"(cycles.*generate.*key\s*pair|generate.*key\s*pair|key\s*pair)", re.I)
_RE_ENCAP  = re.compile(r"(cycles.*encapsulation|for\s+encapsulation|encapsulation)", re.I)
_RE_DECAP  = re.compile(r"(cycles.*decapsulation|for\s+decapsulation|decapsulation)", re.I)

def detect_operation_from_table_text(table_tag: BeautifulSoup) -> str:
    """
    Try to detect the operation by scanning the table's own text.
    This works when the table includes headings like:
      - Cycles to generate a key pair
      - Cycles for encapsulation
      - Cycles for decapsulation
    """
    t = table_tag.get_text(" ", strip=True)
    if _RE_KEYGEN.search(t):
        return "keygen"
    if _RE_ENCAP.search(t):
        return "encaps"
    if _RE_DECAP.search(t):
        return "decaps"
    return "unknown"


def normalize_cycle_table(df: pd.DataFrame, op_name: str, device_label: str, device_id: str, url: str,
                          alg_keep_re: re.Pattern | None) -> pd.DataFrame:
    df2 = normalize_df_headers(df)
    if not looks_like_quantile_table(df2):
        return pd.DataFrame()

    q25 = pick_col(df2, 25)
    q50 = pick_col(df2, 50)
    q75 = pick_col(df2, 75)
    sysc = pick_col(df2, "system")
    if not all([q25, q50, q75, sysc]):
        return pd.DataFrame()

    out = df2[[q25, q50, q75, sysc]].rename(columns={
        q25: "q25_cycles",
        q50: "q50_cycles",
        q75: "q75_cycles",
        sysc: "algorithm",
    }).copy()

    out["q25_cycles"] = clean_cycles_series(out["q25_cycles"])
    out["q50_cycles"] = clean_cycles_series(out["q50_cycles"])
    out["q75_cycles"] = clean_cycles_series(out["q75_cycles"])

    out["operation"] = op_name
    out["device"] = device_label
    out["device_id"] = device_id
    out["source_url"] = url

    if alg_keep_re is not None:
        out = out[out["algorithm"].astype(str).str.contains(alg_keep_re, na=False)]

    out = out.dropna(subset=["q50_cycles"])
    return out


# -------------------------
# Main scrape
# -------------------------

def scrape(args) -> int:
    sess = requests.Session()
    sess.headers.update({"User-Agent": args.user_agent})

    print("Downloading index:", INDEX)
    idx = sess.get(INDEX, timeout=args.timeout)
    idx.raise_for_status()
    soup = BeautifulSoup(idx.text, "html.parser")

    measurement_links: list[str] = []
    for a in soup.find_all("a"):
        if a.get_text(strip=True).lower() == "measurements":
            href = a.get("href")
            if href:
                measurement_links.append(urljoin(BASE, href))

    measurement_links = sorted(set(measurement_links))
    if args.limit > 0:
        measurement_links = measurement_links[:args.limit]

    print("Found measurement pages:", len(measurement_links))

    alg_keep_re = None
    if args.alg_filter and args.alg_filter.lower() != "none":
        alg_keep_re = re.compile(args.alg_filter, re.IGNORECASE)

    all_rows: list[pd.DataFrame] = []

    for i, url in enumerate(measurement_links, 1):
        try:
            print(f"[{i}/{len(measurement_links)}] {url}")
            r = sess.get(url, timeout=args.timeout)
            r.raise_for_status()

            page_soup = BeautifulSoup(r.text, "html.parser")
            device_label = extract_device_label(page_soup) or ""
            device_id = extract_device_id(url)

            # 1) Collect all quantile cycle tables from this page (tag + df)
            page_cycle_tables = []  # list of dicts: {df, tag, op_guess}
            for table_tag in page_soup.find_all("table"):
                dfs = pd.read_html(StringIO(str(table_tag)))
                if not dfs:
                    continue

                df_raw = dfs[0]
                df_norm = normalize_df_headers(df_raw)

                if not looks_like_quantile_table(df_norm):
                    continue

                op_guess = detect_operation_from_table_text(table_tag)
                page_cycle_tables.append({"df": df_raw, "tag": table_tag, "op": op_guess})

            # 2) If all ops are unknown but we have >=3 tables, label by order:
            #    keygen -> encaps -> decaps
            if page_cycle_tables:
                ops = [x["op"] for x in page_cycle_tables]
                if all(o == "unknown" for o in ops) and len(page_cycle_tables) >= 3:
                    ordered = ["keygen", "encaps", "decaps"]
                    for k in range(3):
                        page_cycle_tables[k]["op"] = ordered[k]

                # If we have some known and some unknown, still fill unknown by order
                # (common when detection fails sporadically)
                ordered = ["keygen", "encaps", "decaps"]
                if len(page_cycle_tables) >= 3:
                    for k in range(3):
                        if page_cycle_tables[k]["op"] == "unknown":
                            page_cycle_tables[k]["op"] = ordered[k]

            # 3) Convert each table to rows
            for item in page_cycle_tables:
                op = item["op"]
                norm = normalize_cycle_table(
                    df=item["df"],
                    op_name=op,
                    device_label=device_label,
                    device_id=device_id,
                    url=url,
                    alg_keep_re=alg_keep_re
                )
                if not norm.empty:
                    all_rows.append(norm)

            time.sleep(args.sleep)

        except Exception as e:
            print("ERROR:", url, "->", repr(e))
            continue

    if not all_rows:
        print("No rows extracted.")
        return 2

    df_all = pd.concat(all_rows, ignore_index=True)

    out_path = pathlib.Path(args.out).expanduser()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    df_all.to_csv(out_path, index=False)

    print("Wrote:", out_path)
    print("Rows:", len(df_all))
    print(df_all.head(15).to_string(index=False))

    print("\nOperation counts:")
    print(df_all["operation"].value_counts(dropna=False).to_string())

    print("\nTop algorithms sample:")
    print(df_all["algorithm"].astype(str).value_counts().head(12).to_string())

    return 0


def build_arg_parser():
    p = argparse.ArgumentParser(
        description="Scrape SUPERCOP KEM cycle quantiles per device from bench.cr.yp.to results-kem pages."
    )
    p.add_argument("--out", default="~/pqc_bench/results/supercop_kem_cycles_per_device.csv")
    p.add_argument("--sleep", type=float, default=0.5)
    p.add_argument("--timeout", type=int, default=30)
    p.add_argument("--user-agent", default="pqc-tls-ipd-scraper/1.0 (contact: you@example.com)")
    p.add_argument("--limit", type=int, default=0, help="Limit devices for debugging (0 = all).")
    p.add_argument(
        "--alg-filter",
        default=r"(kyber|ml-?kem)",
        help="Regex of algorithms to keep. Use 'none' to keep all."
    )
    return p


def main():
    parser = build_arg_parser()
    args = parser.parse_args()
    raise SystemExit(scrape(args))


if __name__ == "__main__":
    main()
