"""Step 1: parse every EIA-860 vintage (2010-2025) into harmonised long tables.

Outputs (data/interim/):
  storage_long.pkl   Schedule 3_4, all sheets, 2016-2025       (one row per unit x report year x sheet)
  gen_long.pkl       Schedule 3_1, all sheets, 2010-2025       (all technologies; used for hybrid flags
                                                                and pre-2016 batteries)
  plant_long.pkl     Schedule 2, 2010-2025                     (location, BA, NERC)
  owner_long.pkl     Schedule 4, 2010-2025                     (owners of jointly / third-party owned units)
docs/column_mapping_log.csv  raw -> canonical header map actually applied.
"""
import warnings

import pandas as pd

from common import (FIRST_860_YEAR, INTERIM, LAST_860_YEAR, f860, read_sheet, sheet_kind,
                    write_mapping_log)

warnings.filterwarnings("ignore")  # openpyxl style / xlrd deprecation noise


def parse_kind(kind: str, years) -> pd.DataFrame:
    frames = []
    for y in years:
        path = f860(y, kind)
        for sh in pd.ExcelFile(path).sheet_names:
            k = sheet_kind(sh) if kind in ("generator", "storage") else "all"
            if k == "other":
                continue
            df = read_sheet(path, sh)
            df["report_year"], df["sheet_kind"] = y, k
            frames.append(df)
            print(f"{kind:9s} {y} {sh:28s} rows={len(df):6d}")
    return pd.concat(frames, ignore_index=True)


if __name__ == "__main__":
    INTERIM.mkdir(parents=True, exist_ok=True)
    yrs = range(FIRST_860_YEAR, LAST_860_YEAR + 1)
    parse_kind("storage", range(2016, LAST_860_YEAR + 1)).to_pickle(INTERIM / "storage_long.pkl")
    parse_kind("plant", yrs).to_pickle(INTERIM / "plant_long.pkl")
    parse_kind("owner", yrs).to_pickle(INTERIM / "owner_long.pkl")
    parse_kind("generator", yrs).to_pickle(INTERIM / "gen_long.pkl")
    write_mapping_log()
    print("done")
