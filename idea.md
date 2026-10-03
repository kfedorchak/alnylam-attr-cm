# ATTR-CM HCP Opportunity Scoring Model — Prototype Idea

## Background & Context

Alnylam Pharmaceuticals markets AMVUTTRA (vutrisiran), an RNAi silencer therapy approved in 2025 for transthyretin amyloid cardiomyopathy (ATTR-CM). Despite strong clinical efficacy (35% mortality reduction in HELIOS-B), roughly 80% of the estimated 200,000 U.S. ATTR-CM patients remain untreated — primarily because the disease is chronically underdiagnosed.

The core commercial problem is not competitive share. It is that most ATTR-CM patients are currently being misdiagnosed or undiagnosed, typically as generic HFpEF, hypertensive cardiomyopathy, or hypertrophic cardiomyopathy. The average diagnostic delay is 4–6 years. The goal of this prototype is to model the **opportunity to find those undiagnosed patients** by identifying which physicians and accounts are most likely sitting on a large, unrecognized ATTR-CM population.

This is the analytical problem that Alnylam's internal **Customer & Account Growth** Value Team would be working on.

---

## The Core Analytical Idea

**Physicians with high volumes of ATTR-CM red-flag diagnoses but low volumes of the confirmatory diagnostic test (PYP scan) represent the highest-priority undiagnosed patient opportunity.**

The hypothesis is simple: if a cardiologist is seeing a lot of elderly heart failure patients with thick heart walls, is implanting pacemakers, is doing valve replacements — but has never ordered a nuclear bone scintigraphy scan (PYP scan) to rule out ATTR-CM — they are almost certainly managing a hidden ATTR-CM population.

The model should produce a **per-HCP opportunity score** that combines:
- Volume of red-flag diagnoses in their patient panel (ATTR-CM mimics)
- Volume of extracardiac ATTR-CM red flags (e.g., carpal tunnel surgery)
- Diagnostic behavior: are they ordering PYP scans or not?
- Patient demographics: elderly male skew, African American population (hereditary variant risk)
- Existing treatment behavior: are they prescribing any ATTR-CM therapy?

---

## Data Sources for the Prototype

The prototype should be built primarily on **publicly available CMS data**, which is sufficient to demonstrate the core concept. All of the following are free to download from data.cms.gov or related CMS portals.

### Primary Dataset
**CMS Medicare Part B Physician & Other Supplier Public Use File (PUF)**
- Annual file; most recent available year preferred
- Contains: NPI, provider name, specialty, state, procedure code (HCPCS/CPT), procedure count, Medicare payment
- **Also contains `tot_benes`**: the number of distinct Medicare beneficiaries per provider per procedure code — a frequently overlooked field that enables patient-level rate calculations rather than raw volume counts
- This is the backbone of the model

### Key CPT / HCPCS Codes to Extract

| Code | Description | Signal Type |
|------|-------------|-------------|
| 78300 | Bone scintigraphy, whole body | **PYP scan proxy — the key diagnostic test** |
| 78305 | Bone scintigraphy, multiple areas | PYP scan proxy |
| 78315 | Bone scintigraphy, 3-phase study | PYP scan proxy |
| 93306 | Echo with Doppler | Echo volume (red flag population proxy) |
| 93307 | Echo without Doppler | Echo volume |
| 93308 | Echo follow-up | Echo volume |
| 33206 | Pacemaker insertion, single chamber | Conduction disease red flag |
| 33207 | Pacemaker insertion, dual chamber | Conduction disease red flag |
| 33208 | Pacemaker insertion, biventricular | Conduction disease red flag |
| 64721 | Carpal tunnel release | Extracardiac red flag |
| 33361–33366 | TAVR (transcatheter aortic valve) | Aortic stenosis / ATTR-CM comorbidity |
| 33405 | Surgical aortic valve replacement | Aortic stenosis red flag |

### Key ICD-10 Diagnosis Codes (from CMS inpatient / outpatient data if available)
- I50.30–I50.32: Heart failure with preserved ejection fraction (HFpEF)
- I42.1–I42.2: Hypertrophic cardiomyopathy
- I11.0: Hypertensive heart disease with HF
- I35.0: Nonrheumatic aortic stenosis
- I48.x: Atrial fibrillation
- G56.0x: Carpal tunnel syndrome
- E85.x: Amyloidosis (positive signal — already diagnosed)

### Supporting Datasets
- **NPPES NPI Registry**: Provider specialty, address, group affiliation — used to join and filter to relevant specialties (cardiology, heart failure, nuclear medicine)
- **CMS Open Payments**: Pharma payments to physicians — identifies existing Alnylam relationships, competitor-engaged physicians, and KOLs
- **CMS Hospital Compare**: Hospital-level data for account-level scoring

---

## The Diagnostic Funnel Model

Before describing the output, it's important to frame the underlying analytical structure as a **funnel**, not just a score. The commercial problem is that patients are being lost at multiple stages between "at-risk" and "treated." The model should measure where each HCP is losing patients in that funnel.

```
All cardiac patients seen
        ↓
HFpEF / red-flag patients (ATTR-CM suspects)
        ↓  ← screening rate: % who received a PYP scan
PYP scan ordered
        ↓  ← diagnostic follow-through: % with positive scan who got ATTR-CM diagnosis
ATTR-CM diagnosed
        ↓  ← treatment initiation: % diagnosed who received therapy
AMVUTTRA or stabilizer prescribed
```

A physician with high screening rate but low treatment initiation has a different problem than one with low screening rate. The model should ideally expose where in the funnel each physician is underperforming, not just produce a single opportunity score.

### What's Measurable in Public CMS Data

The `tot_benes` field in the Part B PUF enables the following rate calculations using only free public data:

- **Echo patient volume**: `tot_benes` for CPT 93306/93307/93308 = number of distinct Medicare patients receiving echocardiograms
- **PYP scan patient volume**: `tot_benes` for CPT 78300/78305/78315 (among cardiologists/internists) = ATTR-CM screening population
- **ATTR-CM screening rate (proxy)**: PYP scan patients ÷ echo patients = the core efficiency metric
- **Tafamidis patient volume**: `tot_benes` for tafamidis NDC codes in Part D = existing ATTR-CM treatment base

The screening rate is a materially better feature than raw PYP volume. A cardiologist who performs 500 echos and orders 5 PYP scans (1% screening rate) is a very different account than one who performs 100 echos and orders 5 PYP scans (5% screening rate). Raw volume alone obscures this.

Note: `tot_benes` is subject to the same 11-record suppression threshold as procedure counts. If PYP scan benes are suppressed (< 11), the screening rate cannot be computed directly and the physician should be flagged as likely "Unaware" segment.

### What Commercial Data Adds

In a production setting using Komodo Health, IQVIA LAAD, or Symphony Health, the funnel can be fully populated across all payers:

| Funnel Stage | Public CMS Proxy | Commercial Data Equivalent |
|---|---|---|
| Red-flag patient volume | Echo `tot_benes` (Medicare only) | HFpEF diagnosis count, all payers |
| Screening rate | PYP `tot_benes` ÷ echo `tot_benes` | PYP orders ÷ HFpEF patients, all payers |
| Diagnosis rate | E85.x billing (suppressed for most) | ATTR-CM diagnosis count per HCP |
| Treatment rate | Tafamidis Part D benes | AMVUTTRA + tafamidis + acoramidis Rx per HCP |

The prototype should be architected so that commercial data can be substituted into the same funnel structure when available — the schema should be data-source-agnostic.

---

## Model Output

The prototype should produce a **ranked, filterable list of HCPs** with:

1. **Opportunity Score** (composite, 0–100): weighted combination of red-flag patient volume, ATTR-CM screening rate, diagnostic gap, and early adopter propensity
2. **Screening Rate**: PYP scan patients ÷ echo patients — the core per-patient efficiency metric enabled by `tot_benes`
3. **Funnel Stage**: where in the diagnostic funnel this physician is losing patients (Unaware / Screening / Diagnosing / Treating)
4. **Physician Segment**: Unaware / Awakening / Active Diagnoser / Established (see segmentation logic below)
5. **Red Flag Patient Volume**: estimated ATTR-CM-suspect patient panel size from echo and red-flag `tot_benes`
6. **Early Adopter Propensity**: score based on historical adoption of strain echo, cardiac MRI, TAVR
7. **Account/Geography context**: state, city, practice type, health system affiliation
8. **Open Payments engagement**: whether they've received Alnylam or competitor payments

A visualization layer should allow filtering by state, specialty, score tier, funnel stage, and whether the physician is "PYP-naive" (never ordered a scan).

---

## What This Is Not

- This is not a production system. It is a proof-of-concept using public data to demonstrate the analytical logic.
- The model deliberately uses only Medicare data. In production, Alnylam would use commercial claims data (IQVIA, Symphony, Komodo) which covers all payers and has much better recency. Medicare is nonetheless meaningful here because ATTR-CM is predominantly a disease of elderly patients. Alnylam's CFO stated on the Q4 2025 earnings call that approximately 80% of AMVUTTRA patients across polyneuropathy and cardiomyopathy are Medicare beneficiaries — a higher share than most drugs, reflecting the elderly male demographics of the disease.
- Feature weights in the scoring model are illustrative. A production model would use labeled training data (known ATTR-CM diagnosers vs. non-diagnosers) to calibrate weights empirically.

---

## Key Analytical Concepts to Keep in Mind

- **The echo-to-PYP ratio is the single most important feature.** A cardiologist doing 500 echos/year and 0 PYP scans is a fundamentally different account than one doing 500 echos and 50 PYP scans.
- **Absence of a test is itself a signal.** The model should flag physicians who *should* be ordering PYP scans but aren't, not just reward those who already are.
- **Extracardiac codes are underutilized signals.** Carpal tunnel surgery volume is a proxy for the hereditary ATTR-PN/mixed phenotype population. It appears in a different specialty's billing but is analytically linkable via geography and patient overlap.
- **African American patient population is relevant.** The V122I TTR variant occurs in ~3–4% of African Americans and presents as cardiomyopathy. Accounts serving large African American populations have elevated hereditary ATTR-CM prevalence.
- **The model should distinguish "unaware" from "active diagnoser."** A physician who has ordered 1–2 PYP scans is awakening. A physician with zero is a different intervention target.

---

## Known Data Pitfalls & Limitations

These are real issues that will surface during the build. Decisions should be made explicitly rather than ignored.

### CMS Part B Suppression Threshold
CMS suppresses any row where a provider performed a procedure **fewer than 11 times** in a given year. This means a physician who ordered 5 PYP scans appears identical to one who ordered zero — both show up as a missing or zero row. This is analytically significant because low-volume PYP orderers are "awakening" diagnosers who represent a valuable target segment. Options:
- Treat suppressed rows as zero (conservative, understates awareness)
- Impute a small nonzero value (e.g., 5) for suppressed rows with a flag column
- Create a separate "suppressed but present" category in the segmentation

**Recommended: impute 5 and flag, so the segment can be analyzed separately.**

### PYP Scan CPT Codes Are Not ATTR-CM Specific
CPT codes 78300, 78305, and 78315 are general bone scan codes used across oncology, orthopedics, and rheumatology — not just cardiac amyloidosis. A nuclear medicine physician billing 1,000 bone scans is almost certainly not ordering them all for ATTR-CM. The primary non-cardiac uses are oncology bone metastasis staging (by far the largest source of noise), rheumatology, and orthopedics. Cardiologists do occasionally order bone scintigraphy for other cardiac reasons (cardiac sarcoidosis workup, AL amyloidosis rule-out), but these are rare — when a cardiologist or internist orders a bone scan, ATTR-CM workup is the overwhelmingly likely reason. Options:
- Restrict the analysis to relevant specialties (cardiology, heart failure, internal medicine, geriatrics) so that bone scan volume is more likely cardiac in context
- Apply a discount factor to bone scan volume for non-cardiac specialties
- Treat nuclear medicine and radiology bone scan volume separately from cardiologist-ordered volume

**Recommended: filter the scored population to cardiac and internal medicine specialties; retain nuclear medicine only as a referral destination, not a scored HCP.**

### Cardiologists Order PYP Scans But May Not Bill for Them
In clinical practice, cardiologists typically *order* PYP scans but the nuclear medicine department *performs and bills* for them. This means the billing NPI in Part B data is often the nuclear medicine physician, not the ordering cardiologist. As a result, the cardiologist-level PYP scan signal in public data likely **undercounts physician awareness** — a cardiologist actively diagnosing ATTR-CM may appear to have ordered zero PYP scans because all billing went to nuclear medicine. In production, commercial data vendors handle this with referral linkage data. In the prototype, this is an unavoidable limitation: treat zero PYP scans at the cardiologist level as a strong but imperfect signal of non-diagnosis, not a certainty.

### No Patient-Level Demographics in Part B PUF
The Part B PUF provides procedure volumes per provider but no patient-level detail — no age, sex, race, or diagnosis code. You cannot directly confirm that a cardiologist's echo patients are elderly males with HFpEF. Demographic inference must come from geographic proxies: Census data on age/sex/race distribution by ZIP or county, joined via provider address from NPPES. CMS also publishes geographic beneficiary summary files with demographic breakdowns joinable at the county level.

**This is a real limitation of the public data approach. Document it explicitly in the model output.**

### Data Recency Lag
CMS Part B PUF files are published annually with a 12–18 month lag. The most recently available full year at time of build is likely **2022 or 2023**. This means:
- AMVUTTRA's ATTR-CM approval (March 2025) will not appear in prescribing data
- The diagnostic landscape reflects pre-approval awareness levels, which are lower than today
- Tafamidis prescribing will be visible (approved 2019) and can serve as a proxy for existing ATTR-CM awareness

**Document the data vintage prominently in any output. Frame it as a baseline snapshot, not current state.**

### NPI Instability and Group vs. Individual Records
Providers can have multiple NPIs (individual + group practice). The Part B PUF contains both individual and organizational NPIs. Physicians change practices; historical billing under a prior NPI may not reflect current practice context. How to handle group vs. individual NPI deduplication needs to be decided before the join logic is written.

**Recommended: score at individual NPI level, but display group/practice affiliation from NPPES for account context.**

### Carpal Tunnel CPT Codes Cross-Specialty
Carpal tunnel release (CPT 64721) is billed by hand surgeons and orthopedic surgeons — not cardiologists. It cannot be directly attributed to any individual cardiologist's patient panel. It functions as a **geographic signal** (areas with high carpal tunnel surgery rates may have elevated hereditary ATTR-CM burden) rather than a physician-level signal. Treat accordingly in the model — do not include in the per-HCP score, but consider as a geographic weighting factor.

---

## Scope Decisions to Make Before Building

The following should be explicitly decided in conversation with the agent before writing code. Each has meaningful downstream implications.

**1. Unit of analysis: individual NPI or practice/group?**
Individual NPIs give granularity; group NPIs give stability. For field force targeting, individual physicians matter. For account prioritization, the practice or health system matters. The model should probably produce both, but the primary scored entity should be decided upfront.

**2. Which specialties to include in the scored population?**
Suggested inclusion: Cardiology, Cardiovascular Disease, Heart Failure & Transplant Cardiology, Internal Medicine, Geriatric Medicine. Suggested exclusion from primary scoring (but retain as reference): Nuclear Medicine, Radiology, Thoracic Surgery, Orthopedic Surgery. The specialty field in the Part B PUF uses CMS taxonomy codes; confirm the mapping to NPPES taxonomy codes is consistent before filtering.

**3. How to segment physicians, not just score them?**
A linear 0–100 score is less actionable than a segmentation. Recommended segments:
- **Unaware**: High red-flag volume, zero PYP scans ordered
- **Awakening**: High red-flag volume, low PYP scan volume (note: may be partially invisible due to suppression threshold)
- **Active Diagnoser**: Meaningful PYP scan volume, not yet a known prescriber
- **Established**: Known ATTR-CM prescriber (identifiable via tafamidis prescribing in Part D data)

The scoring model should feed into this segmentation, not replace it.

**4. Geographic output: table, map, or both?**
A state-level choropleth map of opportunity concentration is immediately communicable to a non-technical audience. A ranked HCP table is more operationally useful. Aim for both, but if time-constrained, prioritize the ranked table with geographic filter.

**5. Include Open Payments in v1 or defer?**
Open Payments adds meaningful context (Alnylam-engaged vs. competitor-engaged vs. unengaged) but requires a separate download and join, adding pipeline complexity. Decide whether to include in v1 or treat as a v2 enhancement.

---

## Questions to Ask Claude Code Before Writing Any Code

Ask these explicitly at the start of the session, before any code is written:

1. **"Which specific CMS Part B PUF file and year will you use, and what is the exact download URL or portal path?"** File naming conventions and CMS portal structure have changed over the years. Confirm before downloading — the files are large (several GB).

2. **"How will you handle the 11-record suppression threshold in the Part B PUF?"** Get explicit agreement on the imputation approach before the pipeline is built, since it affects every downstream feature.

3. **"How will you disambiguate cardiac vs. non-cardiac bone scan CPT codes?"** Confirm the specialty filtering logic before feature engineering begins.

4. **"Walk me through the NPPES join — what is the join key, how do you handle group vs. individual NPIs, and what happens to providers who appear in Part B but not in NPPES?"** Edge cases in the join can silently drop or duplicate large numbers of providers.

5. **"What tech stack are you planning, and what does the final deliverable look like?"** The choice between a Python/Pandas pipeline feeding a Streamlit app, a Jupyter notebook with visualizations, or a full web application affects the entire structure. Agree before starting. For interview purposes, a Streamlit app or well-structured notebook is likely the right target — something that can be run locally and demoed interactively.

6. **"How will you validate that the pipeline is working correctly before building the scoring layer?"** Ask for a sanity check step — for example, confirm that known major academic medical centers with established ATTR amyloidosis programs (Mayo Clinic, Cleveland Clinic, Columbia, UCSF) appear in the output with plausible procedure volumes before moving to scoring.

---

## Early Adopter Propensity: A Longitudinal Feature Layer

### The Hypothesis
Physicians who adopted other novel cardiology diagnostics early — before they became standard of care — are more likely to be early adopters of PYP scanning for ATTR-CM. This hypothesis is testable using longitudinal CMS Part B data, because several recent cardiology diagnostic innovations received dedicated CPT codes at known points in time. By examining which physicians billed for these codes early after introduction, a behavioral "early adopter propensity" score can be constructed and used as a feature alongside the current-year red-flag signals.

This feature is valuable precisely because it captures **physician character**, not just current practice patterns. A cardiologist who was ordering strain echos in 2017–2018 when most peers weren't is probably the same type of physician who will order PYP scans in 2024–2025 when most peers aren't yet. The early adopter propensity score helps separate that physician from one who has equivalent red-flag volume but a history of late adoption.

### Key Analog Diagnostics

**1. Strain Echocardiography (CPT 93356) — Strongest Analog**
Myocardial strain imaging received its own dedicated CPT code in 2017. It is both a general early adopter signal and directly relevant to ATTR-CM: the "apical sparing" pattern on strain echo is a recognized red flag that should prompt PYP scan ordering. A cardiologist billing CPT 93356 in 2017–2019 was ahead of the curve on a technique that feeds directly into the ATTR-CM diagnostic pathway.

- **Measurability:** High — CPT 93356 directly available in Part B PUF from 2017 onward
- **Feature construction:** Year of first billing, volume trajectory 2017–2020, adoption tier (early/mid/late)
- **Relevance to ATTR-CM:** Direct — strain echo is part of the ATTR-CM suspicion workup

**2. Cardiac MRI for Cardiomyopathy (CPT 75557–75574) — Strong Analog**
Ordering cardiac MRI for cardiomyopathy workup reflects diagnostic sophistication and a systematic approach to infiltrative heart disease. CMR is used in ATTR-CM diagnosis to identify late gadolinium enhancement patterns. Physicians with meaningful cardiac MRI referral volume for cardiomyopathy indications are thinking carefully about the differential diagnosis of thick-walled heart failure — exactly the clinical problem that conceals ATTR-CM.

- **Measurability:** Moderate — CPT codes exist in Part B but don't distinguish cardiomyopathy indication from other cardiac MRI uses; specialty filtering required
- **Feature construction:** Annual volume of cardiac MRI codes among cardiologists and internists; trend over time
- **Relevance to ATTR-CM:** Indirect but strong — same diagnostic mindset, often the same patient population

**3. TAVR Program Participation (CPT 33361–33366) — Structural Program Indicator**
Early TAVR participation signals that a physician operates within a sophisticated structural heart program with multidisciplinary infrastructure. Since ATTR-CM is found in up to 16% of TAVR patients, centers with mature structural heart programs should theoretically be screening those patients for amyloid. This signal is less about diagnostic curiosity and more about **institutional capability** — does this physician work in an environment equipped to identify and manage ATTR-CM?

- **Measurability:** High — TAVR CPT codes directly in Part B PUF; onset of TAVR billing (pre/post-2015) defines early adopter
- **Feature construction:** Binary flag for TAVR participation; years of TAVR experience by 2022/2023
- **Relevance to ATTR-CM:** Indirect — structural program indicator, aortic stenosis + ATTR-CM comorbidity

**4. PCSK9 Inhibitor Prescribing (Part D) — Treatment Adoption Analog**
PCSK9 inhibitors (evolocumab CPT J0699, alirocumab) launched in 2015 at very high price points (~$14,000/year) requiring prior authorization and careful patient selection. Early prescribers were cardiologists willing to navigate access barriers for expensive new drugs in clearly indicated patients — directly analogous behavioral profile to early AMVUTTRA adoption. This signal lives in Part D data rather than Part B, requiring an additional data join but potentially worth the effort.

- **Measurability:** Moderate — Part D prescriber data; some PCSK9 dosing may route through Part B as medical benefit
- **Feature construction:** Year of first PCSK9 prescription, volume 2015–2018
- **Relevance to ATTR-CM:** Indirect — behavioral analog for expensive new drug adoption, not diagnostic analog

### Implementation Notes

This feature layer requires **longitudinal data across multiple Part B PUF years** (ideally 2017–2023), not just the most recent year. The pipeline should be designed to accommodate multi-year files from the start, since retrofitting a single-year pipeline for longitudinal analysis is non-trivial.

Suggested composite **Early Adopter Propensity Score** (0–4 points):
- +1 if strain echo (93356) billing began 2017–2019
- +1 if cardiac MRI volume (75557–75574) is above median for their specialty
- +1 if TAVR program participation (any billing of 33361–33366) predates 2016
- +1 if PCSK9 prescribing began within 12 months of 2015 approval (requires Part D join)

A physician scoring 3–4 on this propensity score, combined with high red-flag volume and zero current PYP scans, is the highest-priority target in the model — someone with the behavioral profile and institutional context to adopt ATTR-CM screening rapidly once engaged.

### Important Caveat
This hypothesis is analytically elegant but unvalidated. In a production setting, it would need to be tested against a labeled dataset of known ATTR-CM early diagnosers to confirm that early adopter propensity in other domains actually predicts PYP scan adoption. For the prototype, present it as a hypothesis-driven feature with an explicit note that empirical validation would be required before weighting it heavily in a production model.

---

## Suggested Build Sequence

**Phase 1 — Core Pipeline (single most recent year)**
1. Download and parse CMS Part B PUF for the most recent available year
2. Download NPPES NPI registry and join on NPI; filter to relevant specialties
3. Extract all relevant CPT code volumes per NPI (red-flag procedures + PYP scans)
4. Compute the echo-to-PYP ratio and red-flag procedure totals
5. Apply specialty filter to restrict bone scan signal to cardiac/internal medicine providers
6. Validate pipeline against known ATTR amyloidosis centers (Mayo, Cleveland Clinic, Columbia, UCSF)

**Phase 2 — Early Adopter Propensity Layer (multi-year)**
7. Download Part B PUF files for 2017–2022 (or subset thereof)
8. Extract strain echo (93356) and cardiac MRI (75557–75574) volumes per NPI per year
9. Identify year of first billing for each early adopter signal; compute adoption tier
10. Construct composite Early Adopter Propensity Score (0–4) per NPI
11. Join propensity scores to current-year provider table

**Phase 3 — Enrichment & Scoring**
12. Join Open Payments data to flag Alnylam/competitor engagement
13. Optionally join geographic demographic data (Census age/race by county) via provider ZIP from NPPES
14. Build composite Opportunity Score combining red-flag volume, diagnostic gap, and early adopter propensity
15. Apply physician segmentation: Unaware / Awakening / Active Diagnoser / Established

**Phase 4 — Visualization**
16. Build interactive ranked HCP table with filters (state, specialty, segment, score tier)
17. Build state-level choropleth map of aggregate opportunity concentration
18. Add summary statistics and model assumptions panel

The exact implementation, tech stack, scoring weights, and UI design are open for discussion between the agent and the user. If time is constrained, Phase 2 can be deferred — the core pipeline in Phases 1 and 3 is independently valuable and the early adopter layer can be added incrementally.

---

## Why This Matters for the Interview

This prototype maps directly to the stated mandate of Alnylam's **Director, Advanced Analytics — Customer & Account Growth** role. The job description emphasizes: account opportunity prioritization, decision products embedded into core workflows, and turning data-driven insights into deployed decisions. This model is a concrete example of that type of work — using claims data to identify where the field team should focus to unlock the 80% untreated patient population.
