import { useState } from "react";

const data = [
  // ── DIAGNOSTIC SIGNAL ──────────────────────────────────────────────────────
  {
    category: "Diagnostic Signal",
    source: "CMS Medicare Part B Physician & Other Supplier PUF",
    availability: "Public",
    description: "Physician-level Medicare billing data including procedure volumes by CPT code. The core source for identifying which cardiologists and nuclear medicine physicians are ordering PYP scans (CPT 78300–78315), echocardiograms, and other ATTR-relevant imaging. The ratio of echo orders to PYP scan orders is a key proxy for HCP awareness and diagnostic activity.",
    relevance: "High",
  },
  {
    category: "Diagnostic Signal",
    source: "PYP / Bone Scintigraphy CPT Codes",
    availability: "Public",
    description: "Specific CPT codes (78300, 78305, 78315) embedded within CMS Part B data that identify nuclear scintigraphy orders — the definitive non-invasive ATTR-CM diagnostic test. An HCP ordering zero PYP scans despite high HFpEF volume is a primary signal of underdiagnosis opportunity.",
    relevance: "High",
  },
  {
    category: "Diagnostic Signal",
    source: "Echocardiography Procedure Data (CPT 93306–93308)",
    availability: "Public",
    description: "Echo volume by provider from CMS Part B. High echo volume combined with low PYP scan volume indicates a physician seeing thick-walled heart failure patients but not screening for ATTR-CM. The echo-to-PYP ratio is a foundational feature in any opportunity scoring model.",
    relevance: "High",
  },
  {
    category: "Diagnostic Signal",
    source: "AI Echo / AI-ECG Vendor Data (e.g., Us2.ai, Eko, Ultromics)",
    availability: "Paid / Proprietary",
    description: "FDA-cleared AI algorithms applied to echocardiography and ECG signals to flag ATTR-CM-like patterns automatically at point of care. Alnylam is embedding Us2.ai into the AWARE study across 5 health systems. Data from these tools, where accessible, would provide leading-edge patient identification signals upstream of any claims data.",
    relevance: "High",
  },
  {
    category: "Diagnostic Signal",
    source: "AWARE Study Data (Alnylam / Viz.ai)",
    availability: "Internal",
    description: "Prospective real-world data from Alnylam's collaboration with Viz.ai across 5 major U.S. integrated health systems. Captures AI-flagged ATTR-CM suspects, diagnostic follow-through rates, referral patterns, and time-to-diagnosis. Will be the richest leading-indicator dataset Alnylam owns once live.",
    relevance: "High",
  },

  // ── PATIENT POPULATION / DISEASE BURDEN ────────────────────────────────────
  {
    category: "Patient Population & Disease Burden",
    source: "CMS Medicare ICD-10 Diagnosis Data (Part B & Inpatient)",
    availability: "Public",
    description: "Diagnosis codes by provider and facility. Key ICD-10 codes: HFpEF (I50.30–I50.32), hypertrophic cardiomyopathy (I42.1–I42.2), hypertensive cardiomyopathy (I11.0), aortic stenosis (I35.0), atrial fibrillation (I48.x), carpal tunnel syndrome (G56.0x), lumbar spinal stenosis (M48.06), polyneuropathy (G62.9). High volume of these diagnoses in a physician's panel is a direct proxy for their undiagnosed ATTR-CM patient burden.",
    relevance: "High",
  },
  {
    category: "Patient Population & Disease Burden",
    source: "Carpal Tunnel & Orthopedic Surgery CPT Codes",
    availability: "Public",
    description: "CPT codes for carpal tunnel release (64721) and lumbar spine procedures. These extracardiac red flags frequently precede ATTR-CM diagnosis by years. Cardiologists whose patients have high rates of prior orthopedic procedures are seeing a population at elevated ATTR-CM risk — even if the orthopedic and cardiac diagnoses appear unconnected in claims.",
    relevance: "Medium",
  },
  {
    category: "Patient Population & Disease Burden",
    source: "Pacemaker Implantation Volume (CPT 33206–33208)",
    availability: "Public",
    description: "Pacemaker implantation is a red flag for ATTR-CM — amyloid infiltration of the conduction system is a common cause of AV block. High pacemaker implant volume in an elderly male patient panel suggests unrecognized ATTR-CM. Available from CMS Part B.",
    relevance: "Medium",
  },
  {
    category: "Patient Population & Disease Burden",
    source: "Aortic Valve Replacement Volumes (CPT 33361–33366, 33405)",
    availability: "Public",
    description: "ATTR-CM is found in up to 16% of degenerative aortic stenosis patients. High TAVR/SAVR volume at an account, combined with low PYP scan volume, suggests ATTR-CM is being missed in a population where it is highly prevalent. Key for IDN/hospital account prioritization.",
    relevance: "Medium",
  },
  {
    category: "Patient Population & Disease Burden",
    source: "CDC WONDER & State Health Data",
    availability: "Public",
    description: "County-level heart failure prevalence, mortality data, and demographic breakdowns. Used to build a geographic market sizing layer — identifying regions with high concentrations of elderly males, African American populations (elevated V122I hereditary variant risk), or heart failure burden. Helps prioritize geographies before drilling into HCP level.",
    relevance: "Medium",
  },

  // ── HCP PROFILE & TARGETING ─────────────────────────────────────────────────
  {
    category: "HCP Profile & Targeting",
    source: "NPPES NPI Registry",
    availability: "Public",
    description: "National Provider Identifier registry with every licensed U.S. provider, their specialty, practice address, and group affiliations. Essential spine dataset for joining all other HCP-level data. Enables mapping of cardiologists, heart failure specialists, and nuclear medicine physicians to their institutions and patient populations.",
    relevance: "High",
  },
  {
    category: "HCP Profile & Targeting",
    source: "CMS Open Payments (Sunshine Act)",
    availability: "Public",
    description: "All pharmaceutical and device company payments to physicians — speaking fees, consulting, meals, research grants. Identifies which HCPs are already engaged with Alnylam (relationship depth), which are engaged with competitors (Pfizer/BridgeBio), and who the key opinion leaders are. Also flags physicians whose financial relationships might complicate outreach.",
    relevance: "Medium",
  },
  {
    category: "HCP Profile & Targeting",
    source: "IQVIA OneKey / IQVIA Xponent",
    availability: "Paid",
    description: "The industry standard HCP master file and prescription tracking dataset. OneKey provides comprehensive provider profiles, affiliations, specialty classifications, and contact data. Xponent tracks prescriptions written by provider, enabling monitoring of AMVUTTRA adoption, stabilizer prescribing, and competitive dynamics at the physician level. Far more complete and timely than CMS data.",
    relevance: "High",
  },
  {
    category: "HCP Profile & Targeting",
    source: "Symphony Health / Integra Connect Claims",
    availability: "Paid",
    description: "Physician-level longitudinal claims data including both commercial and Medicare patients. More complete payer coverage than CMS data alone. Enables tracking of diagnostic procedures, diagnosis codes, and prescribing patterns with better recency (~1–3 month lag vs. 12–18 months for CMS annual data).",
    relevance: "High",
  },
  {
    category: "HCP Profile & Targeting",
    source: "Komodo Health",
    availability: "Paid",
    description: "Longitudinal patient-level claims analytics platform cited as a data source in Alnylam's 2024 investor presentation materials for commercial market sizing analysis. Enables patient journey mapping from first red-flag symptom through diagnosis and treatment initiation. Particularly powerful for understanding time-to-diagnosis gaps and identifying patients on stabilizers who may be progressing.",
    relevance: "High",
  },

  // ── PRESCRIPTION & TREATMENT TRACKING ─────────────────────────────────────
  {
    category: "Prescription & Treatment Tracking",
    source: "CMS Medicare Part D Prescriber Data",
    availability: "Public",
    description: "Annual physician-level data on drugs prescribed under Part D. Limited utility for AMVUTTRA specifically (it's administered under Part B as a medical benefit, not Part D), but useful for identifying tafamidis prescribers and monitoring stabilizer adoption patterns by HCP.",
    relevance: "Medium",
  },
  {
    category: "Prescription & Treatment Tracking",
    source: "Specialty Pharmacy / Hub Data",
    availability: "Internal",
    description: "Alnylam's patient services hub captures data on every AMVUTTRA prescription — time from Rx to first infusion, pull-through rates, payer adjudication outcomes, patient assistance program utilization, and discontinuation. Critical for measuring treatment initiation barriers at the account level and identifying where field intervention adds most value.",
    relevance: "High",
  },
  {
    category: "Prescription & Treatment Tracking",
    source: "IQVIA LAAD (Longitudinal Access & Adjudication Data)",
    availability: "Paid",
    description: "Patient-level prescription and medical claims linked longitudinally. Enables tracking of individual patients from diagnosis through Rx and follow-up. Supports patient journey analytics, adherence measurement, and identification of patients on stabilizers who may be candidates for silencer therapy based on disease progression signals.",
    relevance: "High",
  },

  // ── ACCOUNT / HEALTH SYSTEM LEVEL ──────────────────────────────────────────
  {
    category: "Account & Health System",
    source: "CMS Hospital Compare / Care Compare",
    availability: "Public",
    description: "Hospital-level quality metrics, heart failure readmission rates, patient volume, and accreditation data. Used to classify accounts by sophistication and patient volume. Hospitals with high heart failure readmission rates and no apparent ATTR-CM treatment activity are high-priority targets for education.",
    relevance: "Medium",
  },
  {
    category: "Account & Health System",
    source: "CMS Hospital Cost Reports",
    availability: "Public",
    description: "Facility-level financial and utilization data including inpatient volumes by DRG. DRG codes for heart failure admissions (291, 292, 293) indicate the scale of a hospital's HF population. Useful for estimating the undiagnosed ATTR-CM burden within an integrated delivery network.",
    relevance: "Medium",
  },
  {
    category: "Account & Health System",
    source: "Definitive Healthcare / Sg2",
    availability: "Paid",
    description: "Commercial databases with detailed hospital and physician group profiles — patient volumes, service line revenue, EHR systems used, payer mix, and affiliation structures. Critical for IDN mapping and understanding which accounts have the infrastructure (e.g., nuclear medicine departments) to actually perform PYP scans.",
    relevance: "Medium",
  },
  {
    category: "Account & Health System",
    source: "AWARE Study Health System Data",
    availability: "Internal",
    description: "Aggregate data from the five health systems in Alnylam's Viz.ai AWARE collaboration — showing AI flagging rates, diagnostic follow-through, and referral patterns. Will enable Alnylam to benchmark health system performance and build evidence for expanding the AI-enabled pathway to additional accounts.",
    relevance: "High",
  },

  // ── PROPRIETARY / ALNYLAM-SPECIFIC ─────────────────────────────────────────
  {
    category: "Alnylam Proprietary",
    source: "Alnylam Act® Genetic Testing Program",
    availability: "Internal",
    description: "De-identified patient-level data from Alnylam's free hereditary ATTR genetic testing program, plus HCP contact information from ordering physicians. Directly identifies physicians who are actively evaluating patients for hereditary ATTR — a strong signal of diagnosis-ready behavior. One of Alnylam's most differentiated proprietary data assets.",
    relevance: "High",
  },
  {
    category: "Alnylam Proprietary",
    source: "CRM / Field Force Interaction Data (Veeva)",
    availability: "Internal",
    description: "All logged interactions between Alnylam field teams and HCPs — call activity, sample requests, speaker program attendance, and rep notes. Essential for modeling relationship depth, identifying white space accounts with no field engagement, and ensuring analytics outputs are integrated into the workflow reps actually use.",
    relevance: "High",
  },
  {
    category: "Alnylam Proprietary",
    source: "DemonsTTRate Observational Study",
    availability: "Internal",
    description: "Alnylam's real-world evidence study collecting longitudinal data on ATTR-CM patients across treatment types. Will generate comparative effectiveness data on vutrisiran vs. stabilizers and combinations in routine clinical practice — informing both medical affairs and commercial analytics on which patient segments benefit most.",
    relevance: "Medium",
  },
  {
    category: "Alnylam Proprietary",
    source: "Internal Market Research & Patient Segmentation",
    availability: "Internal",
    description: "Alnylam's primary market research — HCP surveys, patient interviews, chart audits, and segmentation studies. Provides the 'why' behind claims data patterns: physician attitudinal barriers, patient journey qualitative insights, and account-level competitive dynamics that quantitative data alone cannot explain.",
    relevance: "Medium",
  },
  {
    category: "Alnylam Proprietary",
    source: "DTC Campaign Response Data",
    availability: "Internal",
    description: "Patient response data from Alnylam's direct-to-consumer advertising — search uplift, website visits, HCP inquiries triggered by patient awareness. Can be geographically mapped to identify markets where DTC is driving physician inquiry, enabling more targeted field deployment in activated markets.",
    relevance: "Medium",
  },
];

const categories = [...new Set(data.map(d => d.category))];

const availabilityColors = {
  "Public": { bg: "#e8f5e9", text: "#2e7d32", border: "#a5d6a7" },
  "Paid": { bg: "#fff8e1", text: "#f57f17", border: "#ffcc02" },
  "Internal": { bg: "#e3f2fd", text: "#1565c0", border: "#90caf9" },
  "Paid / Proprietary": { bg: "#fff3e0", text: "#e65100", border: "#ffb74d" },
};

const relevanceColors = {
  "High": { bg: "#ffebee", text: "#c62828" },
  "Medium": { bg: "#f3e5f5", text: "#6a1b9a" },
};

export default function App() {
  const [activeCategory, setActiveCategory] = useState("All");
  const [expandedRow, setExpandedRow] = useState(null);
  const [sortAvailability, setSortAvailability] = useState(null);

  const filtered = data.filter(d =>
    activeCategory === "All" || d.category === activeCategory
  ).filter(d =>
    sortAvailability ? d.availability === sortAvailability : true
  );

  const counts = {
    Public: data.filter(d => d.availability === "Public").length,
    Paid: data.filter(d => d.availability.startsWith("Paid")).length,
    Internal: data.filter(d => d.availability === "Internal").length,
  };

  return (
    <div style={{ fontFamily: "'Segoe UI', sans-serif", background: "#f5f7fa", minHeight: "100vh", padding: 20 }}>
      <div style={{ maxWidth: 1000, margin: "0 auto" }}>

        {/* Header */}
        <div style={{ background: "#1a3a5c", borderRadius: 12, padding: "20px 24px", marginBottom: 20, color: "white" }}>
          <div style={{ fontSize: 11, textTransform: "uppercase", letterSpacing: 2, opacity: 0.7, marginBottom: 4 }}>ATTR-CM HCP Opportunity Model</div>
          <div style={{ fontSize: 22, fontWeight: 700 }}>Data Source Registry</div>
          <div style={{ fontSize: 13, opacity: 0.75, marginTop: 4 }}>{data.length} sources across {categories.length} categories · Tap any row to expand</div>
        </div>

        {/* Availability summary + filter */}
        <div style={{ display: "flex", gap: 10, marginBottom: 16, flexWrap: "wrap" }}>
          {[
            { label: "All Sources", key: null, count: data.length, color: "#1a3a5c" },
            { label: "Public / Free", key: "Public", count: counts.Public, ...availabilityColors["Public"] },
            { label: "Paid / Licensed", key: "Paid", count: counts.Paid, ...availabilityColors["Paid"] },
            { label: "Internal / Proprietary", key: "Internal", count: counts.Internal, ...availabilityColors["Internal"] },
          ].map(f => (
            <button key={f.label} onClick={() => setSortAvailability(f.key)}
              style={{ padding: "8px 14px", borderRadius: 8, border: `1.5px solid ${f.border || "#ccc"}`, cursor: "pointer", fontSize: 12, fontWeight: 600,
                background: sortAvailability === f.key ? (f.bg || "#1a3a5c") : "white",
                color: sortAvailability === f.key ? (f.text || "white") : "#555" }}>
              {f.label} <span style={{ fontWeight: 800 }}>({f.count})</span>
            </button>
          ))}
        </div>

        {/* Category filter */}
        <div style={{ display: "flex", gap: 8, marginBottom: 16, flexWrap: "wrap" }}>
          {["All", ...categories].map(cat => (
            <button key={cat} onClick={() => setActiveCategory(cat)}
              style={{ padding: "6px 12px", borderRadius: 20, border: "1.5px solid #ddd", cursor: "pointer", fontSize: 12,
                background: activeCategory === cat ? "#1a3a5c" : "white",
                color: activeCategory === cat ? "white" : "#555", fontWeight: activeCategory === cat ? 700 : 400 }}>
              {cat}
            </button>
          ))}
        </div>

        {/* Table */}
        <div style={{ background: "white", borderRadius: 12, boxShadow: "0 1px 6px rgba(0,0,0,0.08)", overflow: "hidden" }}>
          {/* Column headers */}
          <div style={{ display: "grid", gridTemplateColumns: "2fr 1fr 0.7fr", gap: 0, background: "#f0f4f8", padding: "10px 16px", fontSize: 11, fontWeight: 700, textTransform: "uppercase", letterSpacing: 1, color: "#555" }}>
            <div>Data Source</div>
            <div>Category</div>
            <div>Availability</div>
          </div>

          {filtered.map((row, i) => {
            const avail = availabilityColors[row.availability] || availabilityColors["Paid"];
            const rel = relevanceColors[row.relevance];
            const isOpen = expandedRow === i;

            return (
              <div key={i} onClick={() => setExpandedRow(isOpen ? null : i)}
                style={{ borderTop: "1px solid #f0f0f0", cursor: "pointer", background: isOpen ? "#f8faff" : "white", transition: "background 0.1s" }}>

                {/* Main row */}
                <div style={{ display: "grid", gridTemplateColumns: "2fr 1fr 0.7fr", gap: 0, padding: "12px 16px", alignItems: "center" }}>
                  <div>
                    <div style={{ fontWeight: 600, fontSize: 13, color: "#1a3a5c" }}>{row.source}</div>
                    {isOpen && (
                      <div style={{ marginTop: 8, fontSize: 12, color: "#444", lineHeight: 1.6, paddingRight: 16 }}>
                        {row.description}
                      </div>
                    )}
                  </div>
                  <div style={{ fontSize: 12, color: "#666" }}>{row.category}</div>
                  <div style={{ display: "flex", flexDirection: "column", gap: 4 }}>
                    <span style={{ fontSize: 11, fontWeight: 700, padding: "3px 8px", borderRadius: 20, background: avail.bg, color: avail.text, border: `1px solid ${avail.border}`, display: "inline-block", width: "fit-content" }}>
                      {row.availability}
                    </span>
                    <span style={{ fontSize: 10, fontWeight: 600, padding: "2px 6px", borderRadius: 20, background: rel.bg, color: rel.text, display: "inline-block", width: "fit-content" }}>
                      {row.relevance} priority
                    </span>
                  </div>
                </div>
              </div>
            );
          })}
        </div>

        <div style={{ marginTop: 12, fontSize: 11, color: "#aaa", textAlign: "center" }}>
          Tap any row to expand description · Sources represent a combination of publicly available, commercially licensed, and Alnylam-internal data assets
        </div>
      </div>
    </div>
  );
}
