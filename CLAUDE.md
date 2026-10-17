# Alnylam: ATTR-CM HCP Opportunity Scoring Model

Prototype that scores U.S. physicians by likely undiagnosed ATTR-CM (transthyretin amyloid
cardiomyopathy) patients: high volumes of red-flag diagnoses but few confirmatory PYP scans.
Background and the analytical idea are in `idea.md`.

## Live site

- **Dashboard: https://attr-cm.streamlit.app** (Streamlit Community Cloud, deploys `app.py` from
  this repo, `kfedorchak/alnylam-attr-cm`). It sleeps when idle; the first visit may need a wake-up click.
- CommandCenter shows this link on the Alnylam page (`~/Claude/CommandCenter/sites.json`).

## Files

- `pipeline.py`: ETL from CMS Part B and Part D 2023 public-use files plus the NPPES NPI registry
  into `data/processed_hcps.csv` (scored and segmented HCPs; committed, so the app runs without the
  raw files). Takes ~10–20 min.
- `download_data.py`: guided download of the three raw CMS and NPPES data files.
- `app.py`: the Streamlit dashboard. Reads `data/processed_hcps.csv`. Run locally with `streamlit run app.py`.
- `alnylam_pipeline.jsx`, `attr_data_sources.jsx`: prototype diagrams of the pipeline and data sources.
- `requirements.txt`: Python dependencies (also used by Streamlit Cloud).
