"""Inspect EIA-860 Schedule 3_4 (Energy Storage) sheet names and headers across years.
Writes a header matrix to docs/schema_3_4_headers.csv for the column-mapping log."""
import sys, pathlib, pandas as pd
RAW = pathlib.Path(sys.argv[1])
rows = []
for y in range(2016, 2026):
    f = RAW / f"eia860/eia860{y}/3_4_Energy_Storage_Y{y}.xlsx"
    xl = pd.ExcelFile(f)
    for sh in xl.sheet_names:
        df = pd.read_excel(f, sheet_name=sh, header=1, nrows=5)
        n = len(pd.read_excel(f, sheet_name=sh, header=1, usecols=[0]))
        print(f"{y} | {sh} | rows={n} | ncols={df.shape[1]}")
        for c in df.columns:
            rows.append({"year": y, "sheet": sh, "column": str(c).strip().replace("\n", " ")})
m = pd.DataFrame(rows)
m.to_csv(sys.argv[2], index=False)
op = m[m.sheet.str.contains("Operable", case=False)]
piv = op.assign(v=1).pivot_table(index="column", columns="year", values="v", fill_value=0)
pd.set_option("display.width", 250, "display.max_rows", 200)
print(piv.astype(int))
