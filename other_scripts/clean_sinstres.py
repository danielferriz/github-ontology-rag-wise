import re
import pandas as pd
from openpyxl import load_workbook

# Helper to normalize strings robustly
def clean_string(value: object) -> str:
    """
    Normalize a cell value to a cleaned string:
    - None / NaN -> ''
    - replace common invisible whitespace (NBSP, zero-width, BOM)
    - collapse multiple whitespace to a single space
    - strip leading/trailing whitespace
    """
    if pd.isna(value):
        return ""
    s = str(value)

    # replace common invisible/odd whitespace characters with a normal space or remove
    s = s.replace("\u00A0", " ")  # non-breaking space
    s = s.replace("\u200B", "")   # zero width space
    s = s.replace("\uFEFF", "")   # BOM
    s = s.replace("\u2060", "")   # word joiner
    # collapse any whitespace sequence (tabs, newlines, multiple spaces) to single space
    s = re.sub(r"\s+", " ", s, flags=re.UNICODE)
    # trim
    s = s.strip()
    return s

def extract_chantier_sinistre(
    filepath: str,
    header_row: int = 4,
    data_start_row: int = 6,
    deduplicate: bool = True
) -> pd.DataFrame:
    """
    Extract 'Chantier' and 'Sinistre' columns from all sheets in an Excel workbook.
    Normalizes strings (removes non-standard whitespace, collapses spaces, strips),
    converts missing values to empty strings, and optionally deduplicates rows.

    Parameters
    ----------
    filepath : str
        Path to Excel file.
    header_row : int
        Row index where headers are located (default 4).
    data_start_row : int
        Row index where table data starts (default 6, since headers are on 4+5).
    deduplicate : bool
        If True, remove duplicates that only differ by whitespace/case.

    Returns
    -------
    pandas.DataFrame
        Columns: ['Chantier', 'Sinistre', 'Sheet Name']
    """
    wb = load_workbook(filename=filepath, data_only=True)
    results = []

    for sheet_name in wb.sheetnames:
        ws = wb[sheet_name]

        # --- Build header list resolving merged cells ---
        headers = []
        for col in range(1, ws.max_column + 1):
            cell = ws.cell(row=header_row, column=col)
            # If the cell falls into a merged range, use the top-left value of the range
            for merged in ws.merged_cells.ranges:
                if cell.coordinate in merged:
                    cell = ws.cell(row=merged.min_row, column=merged.min_col)
                    break
            raw_header = cell.value if cell.value is not None else ""
            headers.append(clean_string(raw_header))

        # --- Read data rows (values_only) starting at data_start_row ---
        rows = [
            row for row in ws.iter_rows(min_row=data_start_row, max_row=ws.max_row, values_only=True)
            if any(cell is not None and str(cell).strip() != "" for cell in row)
        ]
        if not rows:
            continue

        df_sheet = pd.DataFrame(rows, columns=headers)

        # --- Keep only the required columns if present ---
        required_cols = ["Chantier", "Sinistre", "Date"]
        if not all(col in df_sheet.columns for col in required_cols):
            continue

        df_filtered = df_sheet[required_cols].copy()

        # --- Clean every cell (convert to string, normalize whitespace, empty for NaN) ---
        df_filtered = df_filtered.applymap(clean_string)

        # Add sheet name
        df_filtered["Sheet Name"] = sheet_name

        results.append(df_filtered)

    # --- Combine results ---
    if not results:
        return pd.DataFrame(columns=["Chantier", "Sinistre", "Date", "Sheet Name"])

    final_df = pd.concat(results, ignore_index=True)

    # --- Optional deduplication: strip/casefold comparison to remove
    # duplicates that only differ by whitespace/case ---
    if deduplicate:
        # create normalized keys for deduplication (case-insensitive)
        final_df["_norm_chantier"] = final_df["Chantier"].str.casefold()
        final_df["_norm_sinistre"] = final_df["Sinistre"].str.casefold()

        # drop duplicates based on normalized Chantier + Sinistre + Sheet Name
        final_df = final_df.drop_duplicates(
            subset=["_norm_chantier", "_norm_sinistre", "Sheet Name"],
            keep="first"
        ).reset_index(drop=True)

        # drop helper columns
        final_df = final_df.drop(columns=["_norm_chantier", "_norm_sinistre"])

    # Final safety: ensure no None/nan remain
    final_df = final_df.fillna("").astype(str).applymap(clean_string)

    return final_df

def get_eiffage_chantiers():
    df = extract_chantier_sinistre('sinistres.xlsx')

    chantiers = [
    "Basoa 1",
    "Basoa 1 Alaïa",
    "Basoa 1 Iluna",
    "Basoa 1 Iluna 2",
    "Basoa 1 Iluna B",
    "Basoa 2 ( Alaïa )",
    "Basoa 2 ( Alaïa 3 )",
    "Basoa 2 Alaï",
    "Basoa 2 Alaïa",
    "Basoa 3",
    "Basoa 3 Elaura",
    "Basoa 4",
    "Basoa 4 Hegoa",
    "Basoa Alaïa",
    "Basoa E ( 3 )",
    "Basoa parking",
    "Marinadour",
    "Rivadour",
    "Rivadour Agrati"
    ]

    known_df = df[df['Chantier'].isin(chantiers)].reset_index(drop=True).copy()
    return known_df

