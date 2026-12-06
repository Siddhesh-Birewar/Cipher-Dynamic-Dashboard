"""Phase 4a: Inspect and fix swapped women_safety NCRB staged CSV filenames.

Strictly READ-ONLY on `datasets/raw/`, `docs/`, and `configs/`.
Only renames staged CSVs inside `datasets/staging/ncrb_clean/` if their contents are swapped.
Saves inspection results to `datasets/staging/_ncrb_filename_fix.json`.
"""

from __future__ import annotations

import json
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
NCRB_DIR = ROOT / "datasets" / "staging" / "ncrb_clean"

TARGETS = [
    "women_safety__crime_head_wise_city_wise_ipcbns_sll.csv",
    "women_safety__crime_head_wise_stateut_wise_ipcbns_sll.csv",
    "women_safety__police_disposal_city_wise.csv",
    "women_safety__police_disposal_stateut_wise_women.csv",
]

SWAP_PAIRS = [
    (
        "women_safety__crime_head_wise_city_wise_ipcbns_sll.csv",
        "women_safety__crime_head_wise_stateut_wise_ipcbns_sll.csv",
    ),
    (
        "women_safety__police_disposal_city_wise.csv",
        "women_safety__police_disposal_stateut_wise_women.csv",
    ),
]


def inspect_file(path: Path) -> dict:
    df = pd.read_csv(path, nrows=10)
    cols = list(df.columns)
    col1_vals = df.iloc[:5, 1].dropna().astype(str).tolist() if len(cols) > 1 else []
    full_rows = sum(1 for _ in path.open("r", encoding="utf-8")) - 1
    return {
        "file": path.name,
        "rows": full_rows,
        "first_two_cols": cols[:2],
        "sample_col1_values": col1_vals,
    }


def main() -> None:
    before = [inspect_file(NCRB_DIR / name) for name in TARGETS]
    for info in before:
        print(f"BEFORE {info['file']}: rows={info['rows']}, cols={info['first_two_cols']}, sample={info['sample_col1_values']}")

    renames = []
    for city_name, state_name in SWAP_PAIRS:
        p_city = NCRB_DIR / city_name
        p_state = NCRB_DIR / state_name
        city_info = inspect_file(p_city)
        state_info = inspect_file(p_state)

        # Check if city-named file contains state_ut and state-named file contains city
        city_is_state = any("state_ut" in c for c in city_info["first_two_cols"])
        state_is_city = any("city" in c for c in state_info["first_two_cols"])

        if city_is_state and state_is_city:
            tmp = NCRB_DIR / f"_tmp_{city_name}"
            p_city.rename(tmp)
            p_state.rename(p_city)
            tmp.rename(p_state)
            renames.append({
                "swapped": [city_name, state_name],
                "reason": f"{city_name} had {city_info['rows']} rows ({city_info['first_two_cols']}); {state_name} had {state_info['rows']} rows ({state_info['first_two_cols']})",
            })
            print(f"SWAPPED: {city_name} <-> {state_name}")
        else:
            print(f"NO SWAP NEEDED: {city_name} vs {state_name}")

    after = [inspect_file(NCRB_DIR / name) for name in TARGETS]
    out_json = ROOT / "datasets" / "staging" / "_ncrb_filename_fix.json"
    out_json.write_text(json.dumps({"before": before, "renames": renames, "after": after}, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
