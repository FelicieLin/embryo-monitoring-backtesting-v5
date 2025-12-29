

---

## 新增：TE/ICM 表單匯入與訓練集同步
- 腳本：`src/import_grading_form.py`
- 用法：
```bash
python src/import_grading_form.py --excel templates/blast_grading_form.xlsx --db data/annotations/annotations.db --train_ratio 0.8
# 或使用 CSV：
python src/import_grading_form.py --csv data/blast_grading_form_template.csv
```
- 作用：將 TE/ICM 標註匯入 DB（含版本），並自動產出 `data/blast_train.csv` 與 `data/blast_val.csv`。
- 可選：若提供 `data/cell_count_form.csv`，亦會同步 `data/cell_count_train.csv` 與 `data/cell_count_val.csv`。

## 論文版面成長線圖
- 腳本：`src/growth_plot.py`
- 輸出：`reports/figures_paper/growth_overview.png` 與每胚胎 `reports/figures_paper/<id>_growth.png`（統一色系、標註樣式）。

## 參數交互作用分析
- 腳本：`src/analytics.py`
- 輸出：
  - `success_rate_heatmap_age_amh.png`、`success_rate_heatmap_medium_fertilization.png`
  - `te_ratio_age_amh.png`、`icm_ratio_age_amh.png`
  - 對應的 `*.csv` 樞紐表，用於論文表格引用。


---

## Day2/3 細胞數標註表單（Excel）
- 檔案：`templates/cell_count_form.xlsx`（欄位：image_path, image_id, day, label, annotator, timestamp）
- 下拉選單：`2cells, 4cells, 8cells, >8cells`
- CSV 同步模板：`data/cell_count_form.csv`

### 匯入與訓練集同步（與 TE/ICM 一起）
```bash
python src/import_grading_form.py   --excel templates/blast_grading_form.xlsx   --cell_excel templates/cell_count_form.xlsx   --db data/annotations/annotations.db --train_ratio 0.8
```
或使用 CSV：
```bash
python src/import_grading_form.py   --csv data/blast_grading_form_template.csv   --cell_form_csv data/cell_count_form.csv
```

完成後會在 `data/` 看到：`blast_train.csv`、`blast_val.csv`、`cell_count_train.csv`、`cell_count_val.csv`。
