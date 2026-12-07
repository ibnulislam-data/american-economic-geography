# data/user-provided  (integration point for the author's existing research)

Place files from the author's earlier research folder (`Economic_Geography_OpEds`, kept on the author's own computer) here, for example:

- `Op-ed_1.R`
- raw Census county population data
- processed county population / migration datasets
- IRS migration link inventories and analysis outputs

Nothing in this folder is read, modified, or overwritten by the automated pipeline.
Integration plan (not yet done, because these files have not been inspected):

1. Inspect the files and confirm each has a 5-digit county FIPS column (or can be given one).
2. Add a `pipeline/merge_user_files.py` step that left-joins them onto `data/processed/counties.csv`.
3. Add IRS SOI county-to-county migration measures to Chapter 1, labelled separately from Census estimates
   (IRS data are tax-return based; Census data are population estimates; they are not interchangeable).
