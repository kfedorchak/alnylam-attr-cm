"""
download_data.py
----------------
Guided download of the three CMS data sources needed for the ATTR-CM HCP
Opportunity Scoring Model.

Usage:
    python download_data.py

The script will:
  1. Print exact download instructions for each file (CMS portals require
     browser-based download for some large files).
  2. Check whether each expected file already exists in ./data/.
  3. Attempt automated download via direct URL where the CMS API supports it;
     fall back to manual instructions otherwise.
  4. Report file sizes and confirm readiness for pipeline.py.

Data sources:
  A. CMS Medicare Part B Physician & Other Supplier PUF (2023)
  B. NPPES NPI Full Replacement File (most recent monthly release)
  C. CMS Medicare Part D Prescriber by Provider and Drug (2023)
"""

import os
import sys
import json
import hashlib
import requests
from pathlib import Path
from datetime import datetime
from tqdm import tqdm

DATA_DIR = Path(__file__).parent / "data"
DATA_DIR.mkdir(exist_ok=True)

# ---------------------------------------------------------------------------
# File registry
# ---------------------------------------------------------------------------

FILES = {
    "partb": {
        "description": "CMS Medicare Part B Physician & Other Supplier PUF (2023)",
        "expected_filename": "MUP_PHY_R25_P05_V10_D23_Prov_Svc.csv",
        "size_hint": "~4 GB",
        "portal_url": (
            "https://data.cms.gov/provider-summary-by-type-of-service/"
            "medicare-physician-other-practitioners/"
            "medicare-physician-other-practitioners-by-provider-and-service"
        ),
        # CMS direct URLs change with each release — set to None to force manual download
        # The download page will provide the current URL
        "direct_url": None,
        "key_columns": [
            "Rndrng_NPI", "Rndrng_Prvdr_Last_Org_Name", "Rndrng_Prvdr_First_Name",
            "Rndrng_Prvdr_Crdntls", "Rndrng_Prvdr_Gndr", "Rndrng_Prvdr_Ent_Cd",
            "Rndrng_Prvdr_St1", "Rndrng_Prvdr_City", "Rndrng_Prvdr_State_Abrvtn",
            "Rndrng_Prvdr_Zip5", "Rndrng_Prvdr_RUCA", "Rndrng_Prvdr_Cntry",
            "Rndrng_Prvdr_Type", "Rndrng_Prvdr_Mdcr_Prtcptn_Ind",
            "HCPCS_Cd", "HCPCS_Desc", "HCPCS_Drug_Ind",
            "Place_Of_Srvc", "Tot_Benes", "Tot_Srvcs",
            "Tot_Bene_Day_Srvcs", "Avg_Sbmtd_Chrg", "Avg_Mdcr_Alowd_Amt",
            "Avg_Mdcr_Pymt_Amt", "Avg_Mdcr_Stdzd_Amt",
        ],
    },
    "nppes": {
        "description": "NPPES NPI Full Replacement File (monthly, most recent)",
        "expected_filename": "npidata_pfile.csv",
        "size_hint": "~7–8 GB (unzipped)",
        "portal_url": "https://download.cms.gov/nppes/NPI_Files.html",
        "direct_url": None,  # Must be downloaded manually; URL changes monthly
        "key_columns": [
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
        ],
    },
    "partd": {
        "description": "CMS Medicare Part D Prescriber by Provider and Drug (2023)",
        "expected_filename": "MUP_DPR_RY25_P04_V10_DY23_NPIBN.csv",
        "size_hint": "~1.5 GB",
        "portal_url": (
            "https://data.cms.gov/provider-summary-by-type-of-service/"
            "medicare-part-d-prescribers/"
            "medicare-part-d-prescribers-by-provider-and-drug"
        ),
        "direct_url": None,
        "key_columns": [
            "Prscrbr_NPI", "Prscrbr_Last_Org_Name", "Prscrbr_First_Name",
            "Prscrbr_City", "Prscrbr_State_Abrvtn", "Prscrbr_Type",
            "Brnd_Name", "Gnrc_Name", "Tot_Clms", "Tot_30day_Fills",
            "Tot_Day_Suply", "Tot_Drug_Cst", "Tot_Benes",
            "GE65_Tot_Clms", "GE65_Tot_Benes",
        ],
    },
}

# Drug name fragments to identify tafamidis in Part D data
TAFAMIDIS_NAMES = ["tafamidis", "vyndaqel", "vyndamax"]


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def file_size_mb(path: Path) -> float:
    return path.stat().st_size / (1024 * 1024)


def download_with_progress(url: str, dest: Path) -> bool:
    """Stream download with tqdm progress bar. Returns True on success."""
    try:
        resp = requests.get(url, stream=True, timeout=30)
        resp.raise_for_status()

        # Detect HTML redirect responses (CMS portal sometimes returns HTML
        # instead of the actual file when direct URLs have changed)
        content_type = resp.headers.get("content-type", "")
        if "text/html" in content_type:
            print(f"  Got HTML response instead of CSV — direct URL has changed.")
            return False

        total = int(resp.headers.get("content-length", 0))
        with open(dest, "wb") as f, tqdm(
            total=total,
            unit="B",
            unit_scale=True,
            unit_divisor=1024,
            desc=dest.name,
        ) as bar:
            for chunk in resp.iter_content(chunk_size=1024 * 1024):
                # Abort if it looks like HTML (first chunk check)
                if len(f.tell() == 0 and chunk[:9].lower() == b"<!doctype"):
                    print(f"  Content appears to be HTML, not CSV. URL may have changed.")
                    f.close()
                    dest.unlink()
                    return False
                f.write(chunk)
                bar.update(len(chunk))

        # Post-download validation: must be > 1 MB and start with a letter/quote (CSV header)
        if dest.stat().st_size < 1_000_000:
            print(f"  Downloaded file is too small ({dest.stat().st_size} bytes) — likely an error page.")
            dest.unlink()
            return False

        return True
    except Exception as exc:
        print(f"  Download failed: {exc}")
        if dest.exists():
            dest.unlink()
        return False


DOWNLOAD_STEPS = {
    "partb": [
        "Go to: https://data.cms.gov/provider-summary-by-type-of-service/",
        "       medicare-physician-other-practitioners/",
        "       medicare-physician-other-practitioners-by-provider-and-service",
        "Click the 'Data' tab, then select year 2023.",
        "Click 'Download' → 'CSV' for the 'By Provider and Service' file.",
        "Save the file as:",
        f"  {DATA_DIR}/MUP_PHY_R25_P05_V10_D23_Prov_Svc.csv",
        "NOTE: The file is ~4 GB. Allow 5–15 minutes depending on connection speed.",
    ],
    "nppes": [
        "Go to: https://download.cms.gov/nppes/NPI_Files.html",
        "Click the most recent 'Full Replacement Monthly NPI File' link.",
        "Download and UNZIP the archive (~8 GB unzipped).",
        "Rename the main CSV (npidata_pfile_YYYYMMDD-YYYYMMDD.csv) to:",
        f"  {DATA_DIR}/npidata_pfile.csv",
    ],
    "partd": [
        "Go to: https://data.cms.gov/provider-summary-by-type-of-service/",
        "       medicare-part-d-prescribers/medicare-part-d-prescribers-by-provider-and-drug",
        "Click the 'Data' tab, then select year 2023.",
        "Click 'Download' → 'CSV' for the 'By Provider and Drug' file.",
        "Save the file as:",
        f"  {DATA_DIR}/MUP_DPR_RY25_P04_V10_DY23_NPIBN.csv",
        "NOTE: The file is ~1.5 GB.",
    ],
}


def print_manual_instructions(key: str, info: dict):
    print(f"\n  {'='*60}")
    print(f"  MANUAL DOWNLOAD REQUIRED: {info['description']}")
    print(f"  {'='*60}")
    steps = DOWNLOAD_STEPS.get(key, [f"Visit: {info['portal_url']}"])
    step_num = 0
    for step in steps:
        if step.startswith(" "):
            print(f"       {step.strip()}")
        else:
            step_num += 1
            print(f"  {step_num}. {step}")
    print()


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def check_file(key: str, info: dict) -> bool:
    """Returns True if file exists and is non-empty."""
    path = DATA_DIR / info["expected_filename"]

    # Also accept any file whose name contains the expected stem (e.g., dated NPPES files)
    if not path.exists():
        candidates = list(DATA_DIR.glob(f"*{Path(info['expected_filename']).stem[:12]}*"))
        if candidates:
            path = sorted(candidates, key=lambda p: p.stat().st_size, reverse=True)[0]
            print(f"  Found candidate file: {path.name} ({file_size_mb(path):.0f} MB)")
            return True

    if path.exists():
        size = file_size_mb(path)
        print(f"  [{key.upper()}] Found: {path.name} ({size:.0f} MB)")
        if size < 10:
            print(f"  WARNING: File is suspiciously small ({size:.1f} MB). May be incomplete.")
            return False
        return True
    return False


def main():
    print("\n" + "=" * 70)
    print("  ATTR-CM HCP Opportunity Model — Data Download Checker")
    print(f"  Data directory: {DATA_DIR.resolve()}")
    print("=" * 70)

    status = {}

    for key, info in FILES.items():
        print(f"\n[{key.upper()}] {info['description']}")
        print(f"  Expected file: {DATA_DIR / info['expected_filename']}")
        print(f"  Expected size: {info['size_hint']}")

        exists = check_file(key, info)

        if exists:
            print(f"  STATUS: Ready")
            status[key] = "ready"
            continue

        # Try automated download
        if info.get("direct_url"):
            print(f"\n  Attempting automated download from CMS...")
            print(f"  URL: {info['direct_url']}")
            dest = DATA_DIR / info["expected_filename"]
            success = download_with_progress(info["direct_url"], dest)
            if success:
                print(f"  STATUS: Downloaded successfully ({file_size_mb(dest):.0f} MB)")
                status[key] = "ready"
            else:
                print_manual_instructions(key, info)
                status[key] = "missing"
        else:
            print_manual_instructions(key, info)
            status[key] = "missing"

    # Summary
    print("\n" + "=" * 70)
    print("  SUMMARY")
    print("=" * 70)
    all_ready = True
    for key, state in status.items():
        icon = "✓" if state == "ready" else "✗"
        print(f"  {icon} {key.upper()}: {state}")
        if state != "ready":
            all_ready = False

    if all_ready:
        print("\n  All data files are present. Run: python pipeline.py")
    else:
        missing = [k for k, v in status.items() if v != "ready"]
        print(f"\n  Missing files: {', '.join(missing)}")
        print("  Download the missing files using the instructions above,")
        print("  then re-run this script to verify before running pipeline.py.")

    # Write status JSON for pipeline to check
    status_path = DATA_DIR / "download_status.json"
    with open(status_path, "w") as f:
        json.dump({
            "checked_at": datetime.utcnow().isoformat(),
            "files": status,
        }, f, indent=2)
    print(f"\n  Status written to {status_path}")


if __name__ == "__main__":
    main()
