# Real-data source audit

Run (UTC): 2026-12-07T02:12:23.719907Z

| Source | OK | Key facts |
|---|---|---|
| census_pep_2025 | True | bytes=2071735; rows=3195; county_rows=3144; popestimate_cols=['POPESTIMATE2020', 'POPESTIMATE2021', 'POPESTIMATE2022', 'POPESTIMATE2023', 'POPESTIMATE2024', 'POPESTIMATE2025']; has_residual=['RESIDUAL2020', 'RESIDUAL2021', 'RESIDUAL2022', 'RESIDUAL2023', 'RESIDUAL2024', 'RESIDUAL2025']; ct_county_codes=['110', '120', '130', '140', '150', '160', '170', '180', '190']; ct_names=['Capitol Planning Reg |
| acs5_2024 | False | error=JSONDecodeError('Expecting value: line 1 column 1 (char 0)') |
| acs5_2019 | False | error=JSONDecodeError('Expecting value: line 1 column 1 (char 0)') |
| qcew_api_2019 | True | status=200; bytes=3498506; rows=19238; columns=['area_fips', 'own_code', 'industry_code', 'agglvl_code', 'size_code', 'year', 'qtr', 'disclosure_code', 'annual_avg_estabs', 'annual_avg_emplvl', 'total_annual_wages', 'taxable_annual_wages'] |
| qcew_api_2023 | True | status=200; bytes=3561704; rows=19252; columns=['area_fips', 'own_code', 'industry_code', 'agglvl_code', 'size_code', 'year', 'qtr', 'disclosure_code', 'annual_avg_estabs', 'annual_avg_emplvl', 'total_annual_wages', 'taxable_annual_wages'] |
| qcew_api_2024 | True | status=200; bytes=3562701; rows=19299; columns=['area_fips', 'own_code', 'industry_code', 'agglvl_code', 'size_code', 'year', 'qtr', 'disclosure_code', 'annual_avg_estabs', 'annual_avg_emplvl', 'total_annual_wages', 'taxable_annual_wages'] |
| qcew_api_2025 | True | status=200; bytes=3273494; rows=17731; columns=['area_fips', 'own_code', 'industry_code', 'agglvl_code', 'size_code', 'year', 'qtr', 'disclosure_code', 'annual_avg_estabs', 'annual_avg_emplvl', 'total_annual_wages', 'taxable_annual_wages'] |
| qcew_zip_2019 | True | status=200; content_length=150370964; bytes=150370964; n_members=2232; sample_members=['2019.annual.by_industry/', '2019.annual.by_industry/2019.annual 10 10 Total, all industries.csv', '2019.annual.by_industry/2019.annual 101 101 Goods-producing.csv', '2019.annual.by_industry/2019.annual 1011 1011 Natural resources and mining.csv', '2019.annual.by_industry/2019.annual 1012 1012 Construction.csv'] |
| qcew_zip_2025 | True | status=200; content_length=119556141; bytes=119556141; n_members=2160; sample_members=['2025.annual.by_industry/', '2025.annual.by_industry/2025.annual 10 10 Total, all industries.csv', '2025.annual.by_industry/2025.annual 101 101 Goods-producing.csv', '2025.annual.by_industry/2025.annual 1011 1011 Natural resources and mining.csv', '2025.annual.by_industry/2025.annual 1012 1012 Construction.csv'] |
| us_atlas_counties | True | n=3231; ct_ids=['09001', '09003', '09005', '09007', '09009', '09011', '09013', '09015'] |
