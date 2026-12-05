"""Phase 3b: Flatten NCRB Excel Tables into Clean Flat CSVs.

Strictly READ-ONLY on `datasets/raw/`, `docs/`, and `configs/`.
Generates:
- datasets/staging/ncrb_clean/<domain>__<clean_table_name>.csv
- datasets/staging/_ncrb_staging_stats.json
"""

from __future__ import annotations

import json
import re
from pathlib import Path
import openpyxl
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "datasets" / "raw"
NCRB_OUT_DIR = ROOT / "datasets" / "staging" / "ncrb_clean"
STAGING_DIR = ROOT / "datasets" / "staging"


def to_snake_case(text: str) -> str:
    text = text.replace("\n", " ").replace("\r", " ")
    text = re.sub(r"[^a-zA-Z0-9]+", "_", text)
    text = re.sub(r"_+", "_", text).strip("_").lower()
    return text or "col"


def clean_table_slug(stem: str) -> str:
    return to_snake_case(stem)


def expand_merged_cells(ws) -> list[list]:
    """Read worksheet into a 2D list with merged cell values propagated."""
    max_r = ws.max_row
    max_c = ws.max_column
    grid = [[ws.cell(r, c).value for c in range(1, max_c + 1)] for r in range(1, max_r + 1)]
    for rng in ws.merged_cells.ranges:
        val = grid[rng.min_row - 1][rng.min_col - 1]
        for r in range(rng.min_row - 1, rng.max_row):
            for c in range(rng.min_col - 1, rng.max_col):
                grid[r][c] = val
    return grid


def detect_header_and_data_start(grid: list[list]) -> tuple[int, int, int]:
    """Return (header_start, header_end, data_start) 0-based row indices."""
    header_start = None
    col_num_row = None

    for r_idx, row in enumerate(grid[:20]):
        c0 = str(row[0]).strip() if row[0] is not None else ""
        c1 = str(row[1]).strip() if len(row) > 1 and row[1] is not None else ""
        if header_start is None and (
            c0.upper() in {"SL", "SL.", "S.NO", "S.NO.", "SR.NO", "SR. NO."}
            or "STATE/UT" in c1.upper()
            or "CRIME HEAD" in c1.upper()
            or "CITY" in c1.upper()
            or "PLACE OF" in c1.upper()
        ):
            header_start = r_idx
        if re.fullmatch(r"[\[(]1[\])]", c0):
            col_num_row = r_idx
            break

    if header_start is None:
        header_start = 2 if len(grid) > 2 else 0

    if col_num_row is not None and col_num_row > header_start:
        header_end = col_num_row - 1
        data_start = col_num_row + 1
    else:
        # Fallback: find first row after header_start where col 0 is '1' or numeric
        data_start = header_start + 1
        for r_idx in range(header_start + 1, min(len(grid), header_start + 10)):
            c0 = str(grid[r_idx][0]).strip() if grid[r_idx][0] is not None else ""
            if c0 in {"1", "STATES:", "STATE:"}:
                data_start = r_idx
                break
        header_end = max(header_start, data_start - 1)

    return header_start, header_end, data_start


def build_column_names(grid: list[list], header_start: int, header_end: int) -> list[str]:
    num_cols = max(len(r) for r in grid)
    raw_names = []
    seen: dict[str, int] = {}

    for c in range(num_cols):
        parts: list[str] = []
        for r in range(header_start, header_end + 1):
            val = grid[r][c] if c < len(grid[r]) else None
            if val is not None:
                s = str(val).strip()
                if s and (not parts or parts[-1] != s):
                    parts.append(s)
        name = to_snake_case("_".join(parts)) if parts else f"col_{c+1}"
        if name in seen:
            seen[name] += 1
            name = f"{name}_{seen[name]}"
        else:
            seen[name] = 1
        raw_names.append(name)
    return raw_names


def is_footnote_or_divider(row: list) -> bool:
    non_empty = [(i, str(v).strip()) for i, v in enumerate(row) if v is not None and str(v).strip() != ""]
    if not non_empty:
        return True
    # Divider like ['STATES:', None, ...] or single-cell footnote
    if len(non_empty) == 1 and non_empty[0][0] == 0:
        return True
    c0 = str(row[0]).strip().lower() if row[0] is not None else ""
    if c0.startswith(("note", "source", "*", "col.", "as per", "figures", "total may")):
        return True
    return False


def clean_numeric_series(s: pd.Series) -> pd.Series:
    cleaned = (
        s.astype(str)
        .str.strip()
        .str.replace(",", "", regex=False)
        .replace({"": None, "None": None, "nan": None, "-": None, "--": None, "NA": None, "N.A.": None, "NR": None})
    )
    converted = pd.to_numeric(cleaned, errors="coerce")
    non_null_orig = cleaned.notna().sum()
    if non_null_orig > 0 and (converted.notna().sum() / non_null_orig) >= 0.8:
        return converted
    return s


def flatten_excel(path: Path, domain: str) -> dict:
    warnings: list[str] = []
    wb = openpyxl.load_workbook(path, data_only=True)
    sheet_name = "CIIReport" if "CIIReport" in wb.sheetnames else wb.sheetnames[0]
    ws = wb[sheet_name]
    grid = expand_merged_cells(ws)
    wb.close()

    header_start, header_end, data_start = detect_header_and_data_start(grid)
    col_names = build_column_names(grid, header_start, header_end)

    data_rows = []
    for row in grid[data_start:]:
        if is_footnote_or_divider(row):
            continue
        padded = list(row) + [None] * (len(col_names) - len(row))
        data_rows.append(padded[: len(col_names)])

    df = pd.DataFrame(data_rows, columns=col_names)
    # Drop completely empty trailing columns
    df = df.dropna(axis=1, how="all")

    for idx, col in enumerate(df.columns):
        if idx >= 2:
            df[col] = clean_numeric_series(df[col])
        else:
            df[col] = df[col].apply(lambda x: str(x).replace("\n", " ").strip() if pd.notna(x) else None)

    if len(df) == 0:
        warnings.append("0 data rows extracted")

    out_name = f"{domain}__{clean_table_slug(path.stem)}.csv"
    out_path = NCRB_OUT_DIR / out_name
    df.to_csv(out_path, index=False)

    sample_rows = df.head(2).fillna("").to_dict(orient="records")
    return {
        "source_file": path.relative_to(ROOT).as_posix(),
        "output_file": out_path.relative_to(ROOT).as_posix(),
        "domain": domain,
        "sheet_used": sheet_name,
        "rows": len(df),
        "cols": len(df.columns),
        "columns": list(df.columns),
        "sample_rows": sample_rows,
        "warnings": warnings,
    }


def main() -> None:
    NCRB_OUT_DIR.mkdir(parents=True, exist_ok=True)
    xlsx_files = sorted(RAW_DIR.glob("*/ncrb/*.xlsx"))

    results = []
    for f in xlsx_files:
        domain = f.parent.parent.name
        info = flatten_excel(f, domain)
        results.append(info)
        warn_str = f" [WARN: {info['warnings']}]" if info["warnings"] else ""
        print(f"{info['output_file']}: shape=({info['rows']}, {info['cols']}){warn_str}")

    stats_path = STAGING_DIR / "_ncrb_staging_stats.json"
    stats_path.write_text(json.dumps(results, indent=2, default=str), encoding="utf-8")
    print(f"\nFlattened {len(results)} NCRB Excel files into {NCRB_OUT_DIR}")

    text_stats_path = STAGING_DIR / "_text_staging_stats.json"
    if text_stats_path.exists():
        text_stats = json.loads(text_stats_path.read_text(encoding="utf-8"))
        lines = [
            "# Phase 3: Independent Cleaning & Staging Report",
            "",
            "## 1. Staged Text Sources (Parquet)",
            "",
            "| Output File | Input Rows | Output Rows | Dropped Dups | Columns |",
            "|---|---:|---:|---:|---:|",
        ]
        for s in text_stats:
            lines.append(f"| `{s['file']}` | {s['input_rows']:,} | {s['output_rows']:,} | {s['dropped_duplicates']:,} | {len(s['columns'])} |")
        lines.append("")
        for s in text_stats:
            lines.append(f"### `{s['file']}`")
            lines.append(f"- **Columns ({len(s['columns'])}):** `{'`, `'.join(s['columns'])}`")
            if "split_counts" in s:
                lines.append(f"- **Split counts:** {s['split_counts']}")
            if "short_texts_lt_15" in s:
                lines.append(f"- **Short texts (<15 chars):** {s['short_texts_lt_15']}")
            lines.append("")

        lines.extend([
            "## 2. Flattened NCRB Tables (`datasets/staging/ncrb_clean/`)",
            "",
            f"Total tables flattened: **{len(results)}**",
            "",
            "| Output CSV | Domain | Rows | Cols | Warnings |",
            "|---|---|---:|---:|---|",
        ])
        for n in results:
            warn = ", ".join(n["warnings"]) if n["warnings"] else "None"
            lines.append(f"| `{n['output_file']}` | `{n['domain']}` | {n['rows']} | {n['cols']} | {warn} |")

        report_path = ROOT / "reports" / "phase3_staging_report.md"
        report_path.write_text("\n".join(lines), encoding="utf-8")
        print(f"Saved {report_path}")


if __name__ == "__main__":
    main()
