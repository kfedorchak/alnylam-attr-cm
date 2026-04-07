"""
pipeline.py
-----------
ETL pipeline for the ATTR-CM HCP Opportunity Scoring Model.

Reads:
  data/MUP_PHY_R25_P05_V10_D23_Prov_Svc.csv   (CMS Part B PUF 2023)
  data/npidata_pfile.csv                        (NPPES NPI Registry)
  data/MUP_DPR_RY25_P04_V10_DY23_NPIBN.csv    (CMS Part D 2023)

Writes:
  data/processed_hcps.csv   (scored + segmented HCPs, committed to repo)

Usage:
    python pipeline.py [--partb PATH] [--nppes PATH] [--partd PATH]

Runtime estimate: ~10–20 min depending on hardware (large file I/O).
"""

import argparse
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

DATA_DIR = Path(__file__).parent / "data"

# ---------------------------------------------------------------------------
# CPT code groups
# ---------------------------------------------------------------------------

CPT_GROUPS = {
    "pyp": ["78300", "78305", "78315"],
    "echo": ["93306", "93307", "93308"],
    "pacemaker": ["33206", "33207", "33208"],
    "tavr": ["33361", "33362", "33363", "33364", "33365", "33366"],
    "savr": ["33405"],
    "carpal_tunnel": ["64721"],
    "strain_echo": ["93356"],
    "cardiac_mri": ["75557", "75558", "75559", "75560", "75561", "75562", "75563", "75564"],
}

ALL_CPTS = {code for codes in CPT_GROUPS.values() for code in codes}

# ---------------------------------------------------------------------------
# NPPES taxonomy codes for relevant specialties
# ---------------------------------------------------------------------------

# Map NPPES taxonomy code → readable specialty label
TAXONOMY_MAP = {
    # Cardiology
    "207RC0000X": "Cardiology",
    "207RI0011X": "Heart Failure & Transplant Cardiology",
    "207RI0200X": "Interventional Cardiology",
    "207RP1001X": "Pediatric Cardiology",
    "207RN0300X": "Nuclear Cardiology",
    "207RE0101X": "Cardiac Electrophysiology",
    "207RT0003X": "Thoracic & Cardiac Surgery",
    # Internal Medicine
    "207R00000X": "Internal Medicine",
    "207RG0100X": "Geriatric Medicine",
    "207RH0000X": "Hematology (Internal Medicine)",
    # General Practice / Family
    "208000000X": "General Practice",
    "207Q00000X": "Family Medicine",
    # Specialties excluded from scored population (noise in bone scans)
    "207UN0903X": "Nuclear Medicine",
    "2085R0202X": "Diagnostic Radiology",
    "207X00000X": "Orthopedic Surgery",
    "207XS0117X": "Orthopedic Surgery - Hand",
    "207T00000X": "Neurological Surgery",
    "2086S0129X": "Surgery - Vascular",
    "208600000X": "Surgery",
}

# Specialties included in the scored population
INCLUDED_SPECIALTIES = {
    "Cardiology",
    "Heart Failure & Transplant Cardiology",
    "Interventional Cardiology",
    "Nuclear Cardiology",
    "Cardiac Electrophysiology",
    "Internal Medicine",
    "Geriatric Medicine",
}

# CMS Part B PUF specialty string → normalized label (fallback mapping)
PARTB_SPECIALTY_MAP = {
    "Cardiology": "Cardiology",
    "Cardiac Electrophysiology": "Cardiac Electrophysiology",
    "Interventional Cardiology": "Interventional Cardiology",
    "Nuclear Cardiology": "Nuclear Cardiology",
    "Advanced Heart Failure and Transplant Cardiology": "Heart Failure & Transplant Cardiology",
    "Internal Medicine": "Internal Medicine",
    "Geriatric Medicine": "Geriatric Medicine",
    "Family Practice": "Family Medicine",
    "General Practice": "General Practice",
    "Nuclear Medicine": "Nuclear Medicine",
    "Diagnostic Radiology": "Diagnostic Radiology",
    "Orthopedic Surgery": "Orthopedic Surgery",
}

# Tafamidis drug name fragments (Part D)
TAFAMIDIS_NAMES = ["tafamidis", "vyndaqel", "vyndamax"]


# ---------------------------------------------------------------------------
# Step 1: Load & filter Part B
# ---------------------------------------------------------------------------

def load_partb(path: Path) -> pd.DataFrame:
    print(f"\n[1/7] Loading Part B PUF: {path.name}")
    print("      Filtering to relevant CPT codes (this may take a few minutes)...")
    t0 = time.time()

    # Read in chunks to avoid OOM on large file
    chunks = []
    chunk_size = 500_000
    dtype = {
        "Rndrng_NPI": str,
        "HCPCS_Cd": str,
        "Tot_Benes": "Int64",
        "Tot_Srvcs": "float64",
        "Avg_Mdcr_Pymt_Amt": "float64",
    }

    reader = pd.read_csv(
        path,
        dtype=dtype,
        usecols=lambda c: c in [
            "Rndrng_NPI", "Rndrng_Prvdr_Last_Org_Name", "Rndrng_Prvdr_First_Name",
            "Rndrng_Prvdr_Crdntls", "Rndrng_Prvdr_Ent_Cd", "Rndrng_Prvdr_Type",
            "Rndrng_Prvdr_St1", "Rndrng_Prvdr_City",
            "Rndrng_Prvdr_State_Abrvtn", "Rndrng_Prvdr_Zip5",
            "HCPCS_Cd", "Tot_Benes", "Tot_Srvcs", "Avg_Mdcr_Pymt_Amt",
        ],
        chunksize=chunk_size,
        low_memory=False,
    )

    for i, chunk in enumerate(reader):
        # Filter to relevant CPT codes immediately
        filtered = chunk[chunk["HCPCS_Cd"].isin(ALL_CPTS)]
        if len(filtered) > 0:
            chunks.append(filtered)
        if (i + 1) % 10 == 0:
            print(f"      ... processed {(i+1)*chunk_size:,} rows", end="\r")

    df = pd.concat(chunks, ignore_index=True) if chunks else pd.DataFrame()
    elapsed = time.time() - t0
    print(f"\n      Loaded {len(df):,} rows matching CPT codes in {elapsed:.0f}s")

    # Keep only individual NPIs (Type 1; Ent_Cd == "I")
    if "Rndrng_Prvdr_Ent_Cd" in df.columns:
        df = df[df["Rndrng_Prvdr_Ent_Cd"].str.upper() == "I"].copy()
        print(f"      After individual NPI filter: {len(df):,} rows")

    return df


# ---------------------------------------------------------------------------
# Step 2: Pivot Part B to wide format (one row per NPI)
# ---------------------------------------------------------------------------

def pivot_partb(df: pd.DataFrame) -> pd.DataFrame:
    print("\n[2/7] Pivoting Part B to wide format (one row per NPI)...")

    records = []
    grouped = df.groupby("Rndrng_NPI")

    for npi, grp in grouped:
        row = {"npi": npi}

        # Provider name / demographics from first row (same per NPI in Part B)
        first = grp.iloc[0]
        row["last_name"] = first.get("Rndrng_Prvdr_Last_Org_Name", "")
        row["first_name"] = first.get("Rndrng_Prvdr_First_Name", "")
        row["credential"] = first.get("Rndrng_Prvdr_Crdntls", "")
        row["partb_specialty"] = first.get("Rndrng_Prvdr_Type", "")
        row["city_partb"] = first.get("Rndrng_Prvdr_City", "")
        row["state_partb"] = first.get("Rndrng_Prvdr_State_Abrvtn", "")
        row["zip_partb"] = str(first.get("Rndrng_Prvdr_Zip5", ""))

        # Aggregate CPT group volumes
        cpt_lookup = grp.set_index("HCPCS_Cd")

        for group_name, codes in CPT_GROUPS.items():
            codes_present = [c for c in codes if c in cpt_lookup.index]
            if codes_present:
                subset = cpt_lookup.loc[codes_present]
                row[f"{group_name}_srvcs"] = subset["Tot_Srvcs"].sum()
                row[f"{group_name}_benes"] = int(subset["Tot_Benes"].sum(skipna=True))
            else:
                row[f"{group_name}_srvcs"] = 0.0
                row[f"{group_name}_benes"] = 0

        records.append(row)

    wide = pd.DataFrame(records)
    print(f"      Wide table: {len(wide):,} unique individual NPIs")
    return wide


# ---------------------------------------------------------------------------
# Step 3: Load NPPES and join
# ---------------------------------------------------------------------------

def load_nppes(path: Path) -> pd.DataFrame:
    print(f"\n[3/7] Loading NPPES: {path.name} (filtering to Type 1 individual NPIs)...")
    t0 = time.time()

    usecols = [
        "NPI",
        "Entity Type Code",
        "Provider Last Name (Legal Name)",
        "Provider First Name",
        "Provider Middle Name",
        "Provider Credential Text",
        "Provider Business Practice Location Address City Name",
        "Provider Business Practice Location Address State Name",
        "Provider Business Practice Location Address Postal Code",
        "Healthcare Provider Taxonomy Code_1",
        "Healthcare Provider Primary Taxonomy Switch_1",
    ]

    chunks = []
    reader = pd.read_csv(
        path,
        dtype=str,
        usecols=lambda c: c in usecols,
        chunksize=500_000,
        low_memory=False,
    )
    for chunk in reader:
        # Keep only individual (Type 1) NPIs
        if "Entity Type Code" in chunk.columns:
            chunk = chunk[chunk["Entity Type Code"] == "1"]
        chunks.append(chunk)

    nppes = pd.concat(chunks, ignore_index=True)
    nppes = nppes.rename(columns={
        "NPI": "npi",
        "Provider Last Name (Legal Name)": "nppes_last",
        "Provider First Name": "nppes_first",
        "Provider Middle Name": "nppes_middle",
        "Provider Credential Text": "nppes_credential",
        "Provider Business Practice Location Address City Name": "nppes_city",
        "Provider Business Practice Location Address State Name": "nppes_state",
        "Provider Business Practice Location Address Postal Code": "nppes_zip",
        "Healthcare Provider Taxonomy Code_1": "taxonomy_code",
    })
    nppes["taxonomy_label"] = nppes["taxonomy_code"].map(TAXONOMY_MAP).fillna("Other/Unknown")
    elapsed = time.time() - t0
    print(f"      Loaded {len(nppes):,} individual NPIs in {elapsed:.0f}s")
    return nppes[["npi", "nppes_last", "nppes_first", "nppes_credential",
                   "nppes_city", "nppes_state", "nppes_zip",
                   "taxonomy_code", "taxonomy_label"]]


def join_nppes(wide: pd.DataFrame, nppes: pd.DataFrame) -> pd.DataFrame:
    print("\n[4/7] Joining NPPES to Part B records...")
    merged = wide.merge(nppes, on="npi", how="left")
    n_missing = merged["nppes_state"].isna().sum()
    merged["nppes_missing"] = merged["nppes_state"].isna()
    print(f"      Joined. {n_missing:,} NPIs not found in NPPES (flagged).")

    # Use NPPES geography where available, fall back to Part B
    merged["city"] = merged["nppes_city"].fillna(merged["city_partb"])
    merged["state"] = merged["nppes_state"].fillna(merged["state_partb"])
    merged["zip"] = merged["nppes_zip"].fillna(merged["zip_partb"])

    # Build display name
    merged["provider_name"] = (
        merged["nppes_last"].fillna(merged["last_name"]).str.strip().str.title()
        + ", "
        + merged["nppes_first"].fillna(merged["first_name"]).str.strip().str.title()
    )

    # Normalize specialty: prefer NPPES taxonomy label; fall back to Part B specialty string
    merged["specialty"] = merged["taxonomy_label"].where(
        merged["taxonomy_label"] != "Other/Unknown",
        merged["partb_specialty"].map(PARTB_SPECIALTY_MAP).fillna(merged["partb_specialty"])
    )

    return merged


# ---------------------------------------------------------------------------
# Step 4: Specialty filter
# ---------------------------------------------------------------------------

def filter_specialties(df: pd.DataFrame):
    """Returns (scored_df, reference_df)."""
    print("\n[5/7] Applying specialty filter...")
    mask = df["specialty"].isin(INCLUDED_SPECIALTIES)
    scored = df[mask].copy()
    reference = df[~mask].copy()
    print(f"      Scored population:    {len(scored):,} HCPs ({', '.join(INCLUDED_SPECIALTIES)})")
    print(f"      Reference (excluded): {len(reference):,} HCPs (nuclear med, radiology, ortho, etc.)")
    return scored, reference


# ---------------------------------------------------------------------------
# Step 5: Load Part D (tafamidis)
# ---------------------------------------------------------------------------

def load_partd_tafamidis(path: Path) -> pd.DataFrame:
    print(f"\n[6/7] Loading Part D for tafamidis signal: {path.name}...")
    t0 = time.time()
    chunks = []
    reader = pd.read_csv(
        path,
        dtype={"Prscrbr_NPI": str},
        usecols=lambda c: c in [
            "Prscrbr_NPI", "Brnd_Name", "Gnrc_Name", "Tot_Clms", "Tot_Benes",
        ],
        chunksize=500_000,
        low_memory=False,
    )
    for chunk in reader:
        tafa_mask = (
            chunk["Brnd_Name"].str.lower().str.contains("|".join(TAFAMIDIS_NAMES), na=False) |
            chunk["Gnrc_Name"].str.lower().str.contains("|".join(TAFAMIDIS_NAMES), na=False)
        )
        filtered = chunk[tafa_mask]
        if len(filtered) > 0:
            chunks.append(filtered)

    if not chunks:
        print("      WARNING: No tafamidis rows found in Part D. Check drug name spelling.")
        return pd.DataFrame(columns=["npi", "tafamidis_clms", "tafamidis_benes"])

    partd = pd.concat(chunks, ignore_index=True)
    tafa_agg = (
        partd.groupby("Prscrbr_NPI")
        .agg(tafamidis_clms=("Tot_Clms", "sum"), tafamidis_benes=("Tot_Benes", "sum"))
        .reset_index()
        .rename(columns={"Prscrbr_NPI": "npi"})
    )
    elapsed = time.time() - t0
    print(f"      Found {len(tafa_agg):,} tafamidis prescribers in {elapsed:.0f}s")
    return tafa_agg


# ---------------------------------------------------------------------------
# Step 6: Feature engineering & scoring
# ---------------------------------------------------------------------------

def engineer_features(df: pd.DataFrame) -> pd.DataFrame:
    print("\n[7/7] Engineering features and computing scores...")

    # --- PYP suppression handling ---
    # CMS suppresses procedure counts < 11 (they appear as 0 in the data).
    # A provider with zero PYP benes but nonzero echo benes may actually have
    # 1-10 PYP scans that were suppressed. We impute 5 and flag these cases.
    df["pyp_benes_raw"] = df["pyp_benes"].fillna(0).astype(int)
    df["echo_benes"] = df["echo_benes"].fillna(0).astype(int)

    # Flag as "suppressed" if:
    #   - PYP benes == 0 (could be true zero or suppressed)
    #   - Echo benes >= 11 (they have a real echo presence — not a data gap)
    # These are the "awakening" candidates whose true PYP volume is unknown.
    df["pyp_suppressed"] = (df["pyp_benes_raw"] == 0) & (df["echo_benes"] >= 11)
    df["pyp_imputed"] = False

    df["pyp_benes_adj"] = df["pyp_benes_raw"].copy()
    impute_mask = df["pyp_suppressed"]
    # Impute 5 for suppressed rows — preserves a small positive screening rate signal
    # for Awakening providers. Use the "Exclude Imputed Results" toggle in the app
    # to strip these from views when confirmed-only data is preferred.
    df.loc[impute_mask, "pyp_benes_adj"] = 5
    df.loc[impute_mask, "pyp_imputed"] = True

    # --- Screening rate ---
    # NaN when echo volume < 11 (rate not meaningful at low denominator).
    # Awakening providers get a small positive rate (5 / echo_benes) from the imputation above.
    df["screening_rate"] = np.where(
        df["echo_benes"] >= 11,
        df["pyp_benes_adj"] / df["echo_benes"],
        np.nan,
    )

    # --- Red-flag composite volume ---
    for col in ["pacemaker_benes", "tavr_benes", "savr_benes"]:
        df[col] = df[col].fillna(0).astype(int)

    df["redflag_volume"] = (
        df["echo_benes"] +
        df["pacemaker_benes"] +
        df["tavr_benes"] +
        df["savr_benes"]
    )

    # --- Tafamidis (Part D join already done; ensure column exists) ---
    if "tafamidis_benes" not in df.columns:
        df["tafamidis_benes"] = 0
    df["tafamidis_benes"] = df["tafamidis_benes"].fillna(0).astype(int)
    df["tafamidis_clms"] = df.get("tafamidis_clms", pd.Series(0, index=df.index)).fillna(0).astype(int)

    # --- Opportunity Score ---
    # Percentile rank within scored population (0–1)
    df["echo_pctile"] = df["echo_benes"].rank(pct=True)
    df["redflag_pctile"] = df["redflag_volume"].rank(pct=True)

    # For screening rate: higher rate = more aware = lower opportunity.
    # Providers with null screening rate (no echo volume) get median gap score.
    screening_filled = df["screening_rate"].fillna(df["screening_rate"].median())
    df["gap_score"] = 1.0 - screening_filled.rank(pct=True)

    # Weighted composite
    df["opportunity_score"] = (
        0.35 * df["echo_pctile"] +
        0.45 * df["gap_score"] +
        0.20 * df["redflag_pctile"]
    ) * 100

    df["opportunity_score"] = df["opportunity_score"].round(1)

    # Score tier labels
    score_p90 = df["opportunity_score"].quantile(0.90)
    score_p75 = df["opportunity_score"].quantile(0.75)
    score_p50 = df["opportunity_score"].quantile(0.50)

    def score_tier(s):
        if s >= score_p90:
            return "Top 10%"
        elif s >= score_p75:
            return "Top 25%"
        elif s >= score_p50:
            return "Top 50%"
        else:
            return "Lower 50%"

    df["score_tier"] = df["opportunity_score"].apply(score_tier)

    # --- Physician Segmentation ---
    # Active Diagnoser requires both confirmed PYP volume AND echo volume —
    # the echo-to-PYP pipeline must be visible in the billing data.
    # Providers with pyp >= 11 but no echo (typically internists/electrophysiologists
    # who bill PYP directly but don't do echos) are folded into Awakening, since the
    # attribution gap means most cardiologists' PYP ordering isn't visible in Part B anyway.
    conditions = [
        df["tafamidis_benes"] > 0,
        (df["pyp_benes_adj"] >= 11) & (df["echo_benes"] >= 11) & (df["tafamidis_benes"] == 0),
        (df["pyp_benes_adj"] >= 11) & (df["echo_benes"] < 11) & (df["tafamidis_benes"] == 0),
        df["pyp_imputed"] & (df["tafamidis_benes"] == 0),
    ]
    choices = ["Established", "Active Diagnoser", "Awakening", "Awakening"]
    df["segment"] = np.select(conditions, choices, default="Unaware")

    # --- Rank ---
    df = df.sort_values("opportunity_score", ascending=False).reset_index(drop=True)
    df["rank"] = df.index + 1

    seg_counts = df["segment"].value_counts()
    print(f"      Segment distribution:")
    for seg, count in seg_counts.items():
        pct = count / len(df) * 100
        print(f"        {seg:20s}: {count:6,} ({pct:.1f}%)")

    return df


# ---------------------------------------------------------------------------
# Step 7: Geocoding (lat/lon from ZIP for map scatter points)
# ---------------------------------------------------------------------------

def add_coordinates(df: pd.DataFrame) -> pd.DataFrame:
    """Geocode providers using their ZIP code via pgeocode.
    Falls back to state centroids for any ZIP that fails to resolve.
    Applies a small jitter (~0–3 miles) so overlapping providers at the
    same ZIP don't render as a single invisible point.
    """
    import pgeocode

    print("      Geocoding ZIP codes via pgeocode...")
    nomi = pgeocode.Nominatim("us")

    # Extract 5-digit ZIPs; batch-query all unique values in one call
    df["zip5"] = df["zip"].astype(str).str.extract(r"(\d{5})")[0]
    unique_zips = df["zip5"].dropna().unique().tolist()

    result = nomi.query_postal_code(unique_zips)
    zip_lat = dict(zip(unique_zips, result["latitude"].values))
    zip_lon = dict(zip(unique_zips, result["longitude"].values))

    df["lat"] = df["zip5"].map(zip_lat)
    df["lon"] = df["zip5"].map(zip_lon)

    # Fallback: state centroids for any unresolved ZIPs
    STATE_CENTROIDS = {
        "AL": (32.81, -86.79), "AK": (61.37, -152.40), "AZ": (33.73, -111.43),
        "AR": (34.97, -92.37), "CA": (36.78, -119.42), "CO": (39.06, -105.31),
        "CT": (41.60, -72.76), "DE": (39.32, -75.51), "FL": (27.77, -81.69),
        "GA": (33.04, -83.64), "HI": (21.09, -157.50), "ID": (44.24, -114.48),
        "IL": (40.35, -88.99), "IN": (39.85, -86.26), "IA": (42.01, -93.21),
        "KS": (38.53, -96.73), "KY": (37.67, -84.67), "LA": (31.17, -91.87),
        "ME": (44.69, -69.38), "MD": (39.06, -76.80), "MA": (42.23, -71.53),
        "MI": (43.33, -84.54), "MN": (45.69, -93.90), "MS": (32.74, -89.68),
        "MO": (38.46, -92.29), "MT": (46.92, -110.45), "NE": (41.13, -98.27),
        "NV": (38.31, -117.06), "NH": (43.45, -71.56), "NJ": (40.30, -74.52),
        "NM": (34.84, -106.25), "NY": (42.17, -74.95), "NC": (35.63, -79.81),
        "ND": (47.53, -99.78), "OH": (40.39, -82.76), "OK": (35.57, -96.93),
        "OR": (44.57, -122.07), "PA": (40.59, -77.21), "RI": (41.68, -71.51),
        "SC": (33.86, -80.95), "SD": (44.30, -99.44), "TN": (35.75, -86.69),
        "TX": (31.05, -97.56), "UT": (40.15, -111.86), "VT": (44.05, -72.71),
        "VA": (37.77, -78.17), "WA": (47.40, -121.49), "WV": (38.49, -80.95),
        "WI": (44.27, -89.62), "WY": (42.76, -107.30), "DC": (38.90, -77.03),
    }
    missing = df["lat"].isna()
    if missing.any():
        df.loc[missing, "lat"] = df.loc[missing, "state"].map(
            lambda s: STATE_CENTROIDS.get(str(s).upper(), (np.nan, np.nan))[0]
        )
        df.loc[missing, "lon"] = df.loc[missing, "state"].map(
            lambda s: STATE_CENTROIDS.get(str(s).upper(), (np.nan, np.nan))[1]
        )
        n_fallback = missing.sum()
        print(f"      {n_fallback:,} providers fell back to state centroid (ZIP unresolved)")

    # Small jitter (~0.02° ≈ 1–2 miles) so co-located providers don't overlap perfectly
    rng = np.random.default_rng(42)
    n = len(df)
    df["lat"] = df["lat"] + rng.uniform(-0.02, 0.02, n)
    df["lon"] = df["lon"] + rng.uniform(-0.02, 0.02, n)

    resolved = df["lat"].notna().sum()
    print(f"      Geocoded {resolved:,} of {n:,} providers with valid coordinates")
    return df


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def find_file(data_dir: Path, key: str, fallback_glob: str):
    """Find a data file by expected name or glob pattern."""
    candidates = list(data_dir.glob(fallback_glob))
    if candidates:
        return sorted(candidates, key=lambda p: p.stat().st_size, reverse=True)[0]
    return None


def main(partb_path=None, nppes_path=None, partd_path=None):
    print("=" * 70)
    print("  ATTR-CM HCP Opportunity Model — Data Pipeline")
    print("=" * 70)

    # Resolve file paths
    if partb_path is None:
        partb_path = find_file(DATA_DIR, "partb", "MUP_PHY_*.csv")
    if nppes_path is None:
        nppes_path = find_file(DATA_DIR, "nppes", "npidata_pfile*.csv")
    if partd_path is None:
        partd_path = find_file(DATA_DIR, "partd", "MUP_DPR_*.csv")

    missing = []
    for label, path in [("Part B PUF", partb_path), ("NPPES", nppes_path), ("Part D", partd_path)]:
        if path is None or not Path(path).exists():
            missing.append(label)
        else:
            print(f"  Found {label}: {Path(path).name} ({Path(path).stat().st_size / 1e9:.1f} GB)")

    if missing:
        print(f"\nERROR: Missing required data files: {', '.join(missing)}")
        print("Run: python download_data.py")
        sys.exit(1)

    t_total = time.time()

    # Load and filter Part B
    partb_raw = load_partb(Path(partb_path))

    # Pivot to wide format
    wide = pivot_partb(partb_raw)
    del partb_raw  # free memory

    # Load NPPES and join
    nppes = load_nppes(Path(nppes_path))
    merged = join_nppes(wide, nppes)
    del nppes, wide

    # Specialty filter
    scored, reference = filter_specialties(merged)
    del merged

    # Load tafamidis from Part D
    tafa = load_partd_tafamidis(Path(partd_path))
    scored = scored.merge(tafa, on="npi", how="left")
    del tafa

    # Feature engineering and scoring
    scored = engineer_features(scored)

    # Add coordinates for map
    scored = add_coordinates(scored)

    # Select output columns
    output_cols = [
        "rank", "npi", "provider_name", "last_name", "first_name", "credential",
        "specialty", "city", "state", "zip", "lat", "lon",
        "opportunity_score", "score_tier", "segment",
        "echo_benes", "pyp_benes_raw", "pyp_benes_adj", "pyp_imputed", "pyp_suppressed",
        "screening_rate",
        "pacemaker_benes", "tavr_benes", "savr_benes", "redflag_volume",
        "strain_echo_benes", "cardiac_mri_benes",
        "tafamidis_benes", "tafamidis_clms",
        "nppes_missing",
    ]
    # Only keep columns that exist
    output_cols = [c for c in output_cols if c in scored.columns]
    output = scored[output_cols].copy()

    # Export
    out_path = DATA_DIR / "processed_hcps.csv"
    output.to_csv(out_path, index=False)
    elapsed = time.time() - t_total
    print(f"\n{'='*70}")
    print(f"  Pipeline complete in {elapsed/60:.1f} minutes")
    print(f"  Output: {out_path.resolve()}")
    print(f"  Rows:   {len(output):,} scored HCPs")
    print(f"  Size:   {out_path.stat().st_size / 1e6:.1f} MB")

    # Validation summary
    print(f"\n  Validation checkpoints:")
    for state_check in ["MN", "OH", "NY", "CA"]:
        state_top = output[output["state"] == state_check].nlargest(3, "pyp_benes_raw")
        if len(state_top) > 0:
            top_name = state_top.iloc[0]["provider_name"]
            top_pyp = state_top.iloc[0]["pyp_benes_raw"]
            print(f"    {state_check}: top PYP provider = {top_name} ({top_pyp} PYP benes)")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--partb", help="Path to Part B PUF CSV")
    parser.add_argument("--nppes", help="Path to NPPES CSV")
    parser.add_argument("--partd", help="Path to Part D CSV")
    args = parser.parse_args()
    main(partb_path=args.partb, nppes_path=args.nppes, partd_path=args.partd)
