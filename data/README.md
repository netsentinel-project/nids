# data/

Nothing in this folder is committed to git except this file.

```
data/
├── raw/         <- put the corrected CIC-IDS-2017 CSV files here (by hand)
├── interim/     <- cleaned data (made by: python -m src.core build-data)
└── processed/   <- train / val / test parquet files (made by: python -m src.core make-splits)
```

Only the person who builds the data needs `raw/`. Everyone else (and Kaggle) can use a copy of `processed/`.
