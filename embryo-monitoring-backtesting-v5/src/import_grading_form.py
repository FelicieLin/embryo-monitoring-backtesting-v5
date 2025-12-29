# -*- coding: utf-8 -*-
# import_grading_form.py (v5)
"""
將 TE/ICM 標註 Excel/CSV 匯入 SQLite DB，並同步訓練集；
同時支援 Day2/3 細胞數 Excel/CSV 匯入與訓練集同步。

用法：
  python src/import_grading_form.py --excel templates/blast_grading_form.xlsx \
                                    --cell_excel templates/cell_count_form.xlsx \
                                    --db data/annotations/annotations.db --train_ratio 0.8
或：
  python src/import_grading_form.py --csv data/blast_grading_form_template.csv --cell_form_csv data/cell_count_form.csv
"""
import argparse
import sqlite3
from pathlib import Path
import pandas as pd
import numpy as np
from datetime import datetime

TE_SET = {"A","B","C"}
ICM_SET = {"A","B","C"}
CELL_SET = {"2cells","4cells","8cells",">8cells"}

SCHEMA_EXT = """
CREATE TABLE IF NOT EXISTS blast_grades (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    image_id TEXT NOT NULL,
    version_id INTEGER NOT NULL,
    te_grade TEXT,
    icm_grade TEXT,
    annotator TEXT,
    timestamp TEXT,
    FOREIGN KEY(image_id) REFERENCES images(image_id),
    FOREIGN KEY(version_id) REFERENCES annotation_versions(version_id)
);
"""

def ensure_ext_schema(db_path: Path):
    conn = sqlite3.connect(str(db_path)); cur = conn.cursor()
    cur.executescript(SCHEMA_EXT)
    conn.commit(); conn.close()


def create_version(conn, description: str) -> int:
    cur = conn.cursor()
    cur.execute("INSERT INTO annotation_versions(description) VALUES (?)", (description,))
    conn.commit()
    return cur.lastrowid


def upsert_image(conn, image_id: str, file_path: str, day):
    cur = conn.cursor()
    cur.execute("INSERT OR REPLACE INTO images(image_id,file_path,day,operator) VALUES (?,?,?,COALESCE((SELECT operator FROM images WHERE image_id=?), NULL))",
                (image_id, file_path, day, image_id))
    conn.commit()


def insert_blast(conn, image_id: str, version_id: int, te: str, icm: str, annotator: str, ts: str):
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO blast_grades(image_id,version_id,te_grade,icm_grade,annotator,timestamp)
        VALUES (?,?,?,?,?,?)
    """, (image_id, version_id, te, icm, annotator, ts))
    conn.commit()


def load_blast_source(excel_path: str=None, csv_path: str=None) -> pd.DataFrame:
    if excel_path:
        df = pd.read_excel(excel_path, engine='openpyxl')
    elif csv_path:
        df = pd.read_csv(csv_path)
    else:
        return pd.DataFrame()
    cols_lower = {c.lower(): c for c in df.columns}
    rename_map = {}
    for key in ['image_path','image_id','day','te_grade','icm_grade','annotator','timestamp']:
        if key in df.columns:
            rename_map[key] = key
        elif key in cols_lower:
            rename_map[cols_lower[key]] = key
    df = df.rename(columns=rename_map)
    return df


def load_cell_source(excel_path: str=None, csv_path: str=None) -> pd.DataFrame:
    if excel_path:
        df = pd.read_excel(excel_path, engine='openpyxl')
    elif csv_path:
        df = pd.read_csv(csv_path)
    else:
        return pd.DataFrame()
    cols_lower = {c.lower(): c for c in df.columns}
    rename_map = {}
    for key in ['image_path','image_id','day','label','annotator','timestamp']:
        if key in df.columns:
            rename_map[key] = key
        elif key in cols_lower:
            rename_map[cols_lower[key]] = key
    df = df.rename(columns=rename_map)
    return df


def sync_blast_train_val(df: pd.DataFrame, train_ratio: float, out_train: Path, out_val: Path):
    if df.empty:
        return
    valid = df.dropna(subset=['te_grade','icm_grade'])
    valid = valid[valid['te_grade'].astype(str).str.upper().isin(TE_SET) & valid['icm_grade'].astype(str).str.upper().isin(ICM_SET)]
    if valid.empty:
        return
    valid['te_grade'] = valid['te_grade'].astype(str).str.upper()
    valid['icm_grade'] = valid['icm_grade'].astype(str).str.upper()
    rng = np.random.RandomState(42)
    idx = np.arange(len(valid)); rng.shuffle(idx)
    cut = int(len(valid) * train_ratio)
    train = valid.iloc[idx[:cut]]; val = valid.iloc[idx[cut:]]
    cols = ['image_path','image_id','day','te_grade','icm_grade']
    train[cols].to_csv(out_train, index=False, encoding='utf-8')
    val[cols].to_csv(out_val, index=False, encoding='utf-8')


def sync_cell_train_val(df: pd.DataFrame, train_ratio: float, out_train: Path, out_val: Path):
    if df.empty:
        return
    valid = df.dropna(subset=['label'])
    valid = valid[valid['label'].astype(str).isin(CELL_SET)]
    if valid.empty:
        return
    rng = np.random.RandomState(13)
    idx = np.arange(len(valid)); rng.shuffle(idx)
    cut = int(len(valid) * train_ratio)
    train = valid.iloc[idx[:cut]]; val = valid.iloc[idx[cut:]]
    cols = ['image_path','image_id','day','label']
    train[cols].to_csv(out_train, index=False, encoding='utf-8')
    val[cols].to_csv(out_val, index=False, encoding='utf-8')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--excel', type=str, default=None, help='TE/ICM Excel 路徑')
    ap.add_argument('--csv', type=str, default=None, help='TE/ICM CSV 路徑')
    ap.add_argument('--cell_excel', type=str, default=None, help='Day2/3 細胞數 Excel 路徑')
    ap.add_argument('--cell_form_csv', type=str, default=None, help='Day2/3 細胞數 CSV 路徑')
    ap.add_argument('--db', type=str, default='data/annotations/annotations.db', help='SQLite DB 路徑')
    ap.add_argument('--train_ratio', type=float, default=0.8, help='訓練集比例')
    args = ap.parse_args()

    blast_df = load_blast_source(args.excel, args.csv)
    cell_df  = load_cell_source(args.cell_excel, args.cell_form_csv)

    db_path = Path(args.db)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    ensure_ext_schema(db_path)

    # 寫入 DB（僅針對 TE/ICM；細胞數直接用於訓練集同步，不進 DB）
    if not blast_df.empty:
        conn = sqlite3.connect(str(db_path))
        ts_now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        version_id = create_version(conn, f"TE/ICM 匯入 {ts_now}")
        for _, r in blast_df.iterrows():
            image_path = str(r.get('image_path','')).strip()
            image_id   = str(r.get('image_id','')).strip()
            day        = r.get('day', None)
            te         = r.get('te_grade', None)
            icm        = r.get('icm_grade', None)
            annotator  = r.get('annotator', None)
            ts         = str(r.get('timestamp','')) or ts_now
            if not image_id:
                continue
            upsert_image(conn, image_id, image_path, day)
            if te and icm:
                te_u = str(te).upper(); icm_u = str(icm).upper()
                if te_u in TE_SET and icm_u in ICM_SET:
                    insert_blast(conn, image_id, version_id, te_u, icm_u, annotator, ts)
        conn.close()

    # 同步訓練集
    sync_blast_train_val(blast_df, args.train_ratio, Path('data/blast_train.csv'), Path('data/blast_val.csv'))
    sync_cell_train_val(cell_df,  args.train_ratio, Path('data/cell_count_train.csv'), Path('data/cell_count_val.csv'))

if __name__ == '__main__':
    main()
