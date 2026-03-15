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
# Helpers: table detection
# -------------------------

def normalize_df_headers(df: pd.DataFrame) -> pd.DataFrame:
    """
    Normalizes headers so the cycle tables become usable.

    Handles:
    - MultiIndex columns (keep the last level)
    - "header row is actually first data row" (promote row 0 to header if it contains 'system')
    - strips whitespace
    """
    out = df.copy()

    # Flatten MultiIndex columns (common when there are multiple header rows)
    if isinstance(out.columns, pd.MultiIndex):
        out.columns = [str(t[-1]).strip() for t in out.columns]

    out.columns = [str(c).strip() for c in out.columns]
    cols_l = [c.lower() for c in out.columns]

    # If system isn't in the columns, pandas likely treated the header row as data
    if "system" not in cols_l and len(out) > 0:
        first_row = [str(x).strip() for x in out.iloc[0].tolist()]
        first_l = [x.lower() for x in first_row]
        if "system" in first_l:
            out = out.iloc[1:].copy()
            out.columns = [str(c).strip() for c in first_row]

    # Final clean
    out.columns = [str(c).strip() for c in out.columns]
    return out


def looks_like_quantile_table(df: pd.DataFrame) -> bool:
    """
    Checks if df resembles the SUPERCOP quantile cycle tables:
    columns include system and 25/50/75 (sometimes as 25%, 25, etc).
    """
    cols = [str(c).strip().lower().replace(" ", "") for c in df.columns]

    has_system = any(c == "system" or "system" in c for c in cols)

    def has_q(q: int) -> bool:
        qstr = str(q)
        for c in cols:
            # matches: "25", "25%", "25%.1", "25%foo"
            if c == qstr or c == f"{qstr}%" or c.startswith(f"{qstr}%") or c.startswith(qstr):
                return True
        return False

    return has_system and has_q(25) and has_q(50) and has_q(75)


def pick_col(df: pd.DataFrame, want) -> str | None:
    """
    Picks a column by intent.
    want can be: "system" or 25/50/75
    """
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
    """
    Converts values like '12345?' or '12345 ?' into numeric.
    """
    s2 = s.astype(str)
    s2 = s2.str.replace("?", "", regex=False)
    s2 = s2.str.replace(",", "", regex=False)
    s2 = s2.str.strip()
    return pd.to_numeric(s2, errors="coerce")


# -------------------------
# Helpers: page parsing
# -------------------------

def extract_device_label(soup: BeautifulSoup) -> str:
    """
    Gets the human-readable device label from the measurement page header.
    """
    # Usually in an h1/h2:
    # "Measurements of key-encapsulation mechanisms on one machine: amd64; ...; supercop-YYYYMMDD"
    h = soup.find(["h1", "h2"])
    if h:
        txt = h.get_text(" ", strip=True)
        if "Measurements of key-encapsulation mechanisms on one machine" in txt and ":" in txt:
            return txt.split(":", 1)[1].strip()

    # Fallback: search any text node
    node = soup.find(string=re.compile(r"Measurements of key-encapsulation mechanisms on one machine", re.I))
    if node:
        txt = str(node).strip()
        if ":" in txt:
            return txt.split(":", 1)[1].strip()

    return ""


def extract_device_id(url: str) -> str:
    """
    Extracts the device page id from URL, e.g.:
    https://bench.cr.yp.to/results-kem/amd64-freshwrap,big.html -> amd64-freshwrap,big
    """
    path = urlparse(url).path
    name = path.split("/")[-1]
    return name.replace(".html", "")


def guess_table_operation(table_tag: BeautifulSoup) -> str:
    """
    Looks backwards from the table in the DOM to detect whether it belongs to:
    - keygen (Cycles to generate a key pair)
    - encaps (Cycles for encapsulation)
    - decaps (Cycles for decapsulation)

    Returns: keygen / encaps / decaps / unknown
    """
    # Walk up to 25 elements backwards
    cur = table_tag
    for _ in range(25):
        cur = cur.find_previous()
        if cur is None:
            break

        if cur.name in ("h1", "h2", "h3", "b", "strong", "p", "div"):
            t = cur.get_text(" ", strip=True).lower()

            if "cycles to generate a key pair" in t or "generate a key pair" in t or "generate a key" in t:
                return "keygen"
            if "cycles for encapsulation" in t or "for encapsulation" in t:
                return "encaps"
            if "cycles for decapsulation" in t or "for decapsulation" in t:
                return "decaps"

    return "unknown"


def normalize_cycle_table(df: pd.DataFrame, op_name: str, device_label: str, device_id: str, url: str,
                          alg_keep_re: re.Pattern | None) -> pd.DataFrame:
    """
    Produces long-form rows:
    device, device_id, operation, algorithm, q25_cycles, q50_cycles, q75_cycles, source_url
    """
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

    # Filter algorithms if requested (default: keep kyber/ml-kem)
    if alg_keep_re is not None:
        out = out[out["algorithm"].astype(str).str.contains(alg_keep_re, na=False)]

    out = out.dropna(subset=["q50_cycles"])
    return out


# -------------------------
# Main scrape logic
# -------------------------

def scrape(args) -> int:
    sess = requests.Session()
    sess.headers.update({"User-Agent": args.user_agent})

    print("Downloading index:", INDEX)
    idx = sess.get(INDEX, timeout=args.timeout)
    idx.raise_for_status()

    soup = BeautifulSoup(idx.text, "html.parser")

    # Collect all "Measurements" links from the index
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

    # Compile algorithm filter regex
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

            # Parse each HTML <table> individually so we never lose tag<->df alignment
            for table_tag in page_soup.find_all("table"):
                # Read only this table
                dfs = pd.read_html(StringIO(str(table_tag)))
                if not dfs:
                    continue
                df = dfs[0]

                op = guess_table_operation(table_tag)
                norm = normalize_cycle_table(
                    df=df,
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
        print("This usually means pandas didn't recognize cycle table headers.")
        print("Try: --alg-filter none (to test) and/or --limit 1 to debug a single page.")
        return 2

    df_all = pd.concat(all_rows, ignore_index=True)

    # Optional: drop 'unknown' operation rows if you only want clean keygen/encaps/decaps
    if args.drop_unknown_ops:
        df_all = df_all[df_all["operation"].isin(["keygen", "encaps", "decaps"])].copy()

    # Write CSV
    out_path = pathlib.Path(args.out).expanduser()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    df_all.to_csv(out_path, index=False)

    print("Wrote:", out_path)
    print("Rows:", len(df_all))
    print(df_all.head(15).to_string(index=False))

    # Quick sanity counts
    print("\nOperation counts:")
    print(df_all["operation"].value_counts(dropna=False).to_string())

    print("\nTop algorithms sample:")
    print(df_all["algorithm"].astype(str).value_counts().head(10).to_string())

    return 0


def build_arg_parser():
    p = argparse.ArgumentParser(
        description="Scrape SUPERCOP KEM cycle quantiles (per device) from bench.cr.yp.to results-kem pages."
    )
    p.add_argument(
        "--out",
        default="~/pqc_bench/results/supercop_kem_cycles_per_device.csv",
        help="Output CSV path."
    )
    p.add_argument(
        "--sleep",
        type=float,
        default=0.5,
        help="Sleep seconds between requests."
    )
    p.add_argument(
        "--timeout",
        type=int,
        default=30,
        help="HTTP timeout seconds."
    )
    p.add_argument(
        "--user-agent",
        default="pqc-tls-ipd-scraper/1.0 (contact: you@example.com)",
        help="User-Agent header."
    )
    p.add_argument(
        "--limit",
        type=int,
        default=0,
        help="Limit number of devices (0 = no limit). Useful for debugging."
    )
    p.add_argument(
        "--alg-filter",
        default=r"(kyber|ml-?kem)",
        help="Regex for algorithms to keep. Use 'none' to keep everything."
    )
    p.add_argument(
        "--drop-unknown-ops",
        action="store_true",
        help="Drop rows where operation detection failed (operation=unknown)."
    )
    return p


def main():
    parser = build_arg_parser()
    args = parser.parse_args()
    raise SystemExit(scrape(args))


if __name__ == "__main__":
    main()
