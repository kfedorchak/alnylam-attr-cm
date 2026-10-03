import { useState } from "react";

const COLORS = {
  ttr: "#1a6b9a",
  rare: "#2a9d8f",
  pipeline_ttr: "#5badda",
  pipeline_cv: "#e76f51",
  pipeline_neuro: "#9b5de5",
  pipeline_metabolic: "#f4a261",
  pipeline_other: "#6c757d",
};

const approvedProducts = [
  {
    name: "AMVUTTRA",
    generic: "vutrisiran",
    indication: "ATTR Amyloidosis (PN & CM)",
    franchise: "TTR",
    revenue2025: 2314,
    growth: "+103% YoY",
    status: "Approved",
    note: "Flagship product. CM approval March 2025 drove breakout launch.",
    color: COLORS.ttr,
  },
  {
    name: "ONPATTRO",
    generic: "patisiran",
    indication: "ATTR Amyloidosis (PN)",
    franchise: "TTR",
    revenue2025: 173,
    growth: "−22% YoY",
    status: "Approved",
    note: "First-gen TTR. Patients migrating to AMVUTTRA.",
    color: COLORS.ttr,
  },
  {
    name: "GIVLAARI",
    generic: "givosiran",
    indication: "Acute Hepatic Porphyria",
    franchise: "Rare",
    revenue2025: 308,
    growth: "+18% YoY",
    status: "Approved",
    note: "Steady rare disease performer. Part of $500M Rare franchise.",
    color: COLORS.rare,
  },
  {
    name: "OXLUMO",
    generic: "lumasiran",
    indication: "Primary Hyperoxaluria Type 1",
    franchise: "Rare",
    revenue2025: 191,
    growth: "+18% YoY",
    status: "Approved",
    note: "Steady rare disease performer. Part of $500M Rare franchise.",
    color: COLORS.rare,
  },
];

const pipelineProducts = [
  {
    name: "Nucresiran",
    indication: "ATTR Amyloidosis (PN & CM)",
    phase: "Phase 3",
    phaseNum: 3,
    area: "TTR",
    partner: null,
    timeline: "PN: ~2028 | CM: ~2030",
    note: "Next-gen TTR silencer. >95% knockdown, twice-annual dosing. No Sanofi royalties — key margin unlock post-2030.",
    color: COLORS.pipeline_ttr,
  },
  {
    name: "Zilebesiran",
    indication: "Hypertension",
    phase: "Phase 3",
    phaseNum: 3,
    area: "Cardiovascular",
    partner: "Roche",
    timeline: "ZENITH outcomes trial underway",
    note: "Partner-led with Roche. Twice-yearly dosing. Up to 11,000 patients across 30+ countries.",
    color: COLORS.pipeline_cv,
  },
  {
    name: "Mivelsiran",
    indication: "Cerebral Amyloid Angiopathy / Alzheimer's",
    phase: "Phase 2",
    phaseNum: 2,
    area: "Neurology",
    partner: null,
    timeline: "CAA: enrollment completing | AD: Phase 2 initiated",
    note: "Dual indication. Phase 1 data showed potent CSF knockdown with encouraging safety.",
    color: COLORS.pipeline_neuro,
  },
  {
    name: "ALN-HTT02",
    indication: "Huntington's Disease",
    phase: "Phase 1",
    phaseNum: 1,
    area: "Neurology",
    partner: "Regeneron",
    timeline: "Data readout expected 2026",
    note: "Novel exon-1-targeting approach. Partner-led with Regeneron.",
    color: COLORS.pipeline_neuro,
  },
  {
    name: "ALN-6400",
    indication: "Bleeding Disorders / HHT",
    phase: "Phase 1/2",
    phaseNum: 1.5,
    area: "Other",
    partner: null,
    timeline: "Phase 1 data H2 2026; Phase 2 in HHT underway",
    note: "Targets plasminogen. Proof-of-concept in hereditary hemorrhagic telangiectasia.",
    color: COLORS.pipeline_other,
  },
  {
    name: "ALN-4324",
    indication: "Type 2 Diabetes",
    phase: "Phase 1",
    phaseNum: 1,
    area: "Metabolic",
    partner: null,
    timeline: "Early clinical",
    note: "Targets Grb14. Part of Alnylam's metabolic disease expansion.",
    color: COLORS.pipeline_metabolic,
  },
  {
    name: "ALN-2232",
    indication: "Obesity & Weight Management",
    phase: "Phase 1",
    phaseNum: 1,
    area: "Metabolic",
    partner: null,
    timeline: "Early clinical",
    note: "Targets ACVR1C. Fat-specific weight loss mechanism.",
    color: COLORS.pipeline_metabolic,
  },
  {
    name: "ALN-5288",
    indication: "Alzheimer's Disease",
    phase: "Phase 1",
    phaseNum: 1,
    area: "Neurology",
    partner: "Partner",
    timeline: "Early clinical",
    note: "Targets MAPT (tau). Partner-led program.",
    color: COLORS.pipeline_neuro,
  },
];

const totalRevenue = approvedProducts.reduce((s, p) => s + p.revenue2025, 0);

export default function App() {
  const [selectedProduct, setSelectedProduct] = useState(null);
  const [activeTab, setActiveTab] = useState("overview");

  return (
    <div style={{ fontFamily: "'Segoe UI', sans-serif", background: "#f8f9fb", minHeight: "100vh", padding: "20px" }}>
      <div style={{ maxWidth: 900, margin: "0 auto" }}>

        {/* Header */}
        <div style={{ background: "#1a3a5c", borderRadius: 12, padding: "20px 24px", marginBottom: 20, color: "white" }}>
          <div style={{ fontSize: 11, textTransform: "uppercase", letterSpacing: 2, opacity: 0.7, marginBottom: 4 }}>Alnylam Pharmaceuticals</div>
          <div style={{ fontSize: 22, fontWeight: 700 }}>Product Portfolio & Pipeline</div>
          <div style={{ fontSize: 13, opacity: 0.75, marginTop: 4 }}>2025 Full Year Revenue · Pipeline as of Feb 2026</div>
        </div>

        {/* Tabs */}
        <div style={{ display: "flex", gap: 8, marginBottom: 16 }}>
          {["overview", "revenue", "pipeline"].map(tab => (
            <button key={tab} onClick={() => setActiveTab(tab)} style={{
              padding: "8px 18px", borderRadius: 8, border: "none", cursor: "pointer", fontSize: 13, fontWeight: 600,
              background: activeTab === tab ? "#1a3a5c" : "white",
              color: activeTab === tab ? "white" : "#444",
              boxShadow: "0 1px 4px rgba(0,0,0,0.1)"
            }}>
              {tab.charAt(0).toUpperCase() + tab.slice(1)}
            </button>
          ))}
        </div>

        {/* OVERVIEW TAB */}
        {activeTab === "overview" && (
          <div>
            {/* Revenue summary cards */}
            <div style={{ display: "grid", gridTemplateColumns: "repeat(3, 1fr)", gap: 12, marginBottom: 20 }}>
              {[
                { label: "Total Net Product Revenue", value: "$2.99B", sub: "FY2025 · +81% YoY", color: "#1a3a5c" },
                { label: "TTR Franchise", value: "$2.49B", sub: "AMVUTTRA + ONPATTRO · 83% of total", color: COLORS.ttr },
                { label: "Rare Disease Franchise", value: "$499M", sub: "GIVLAARI + OXLUMO · 17% of total", color: COLORS.rare },
              ].map(c => (
                <div key={c.label} style={{ background: "white", borderRadius: 10, padding: "14px 16px", borderTop: `3px solid ${c.color}`, boxShadow: "0 1px 4px rgba(0,0,0,0.07)" }}>
                  <div style={{ fontSize: 11, color: "#888", marginBottom: 4 }}>{c.label}</div>
                  <div style={{ fontSize: 22, fontWeight: 700, color: c.color }}>{c.value}</div>
                  <div style={{ fontSize: 11, color: "#aaa", marginTop: 2 }}>{c.sub}</div>
                </div>
              ))}
            </div>

            {/* Approved products grid */}
            <div style={{ marginBottom: 12, fontSize: 13, fontWeight: 700, color: "#333", textTransform: "uppercase", letterSpacing: 1 }}>
              ✅ Approved Products (4)
            </div>
            <div style={{ display: "grid", gridTemplateColumns: "repeat(2, 1fr)", gap: 12, marginBottom: 24 }}>
              {approvedProducts.map(p => (
                <div key={p.name} onClick={() => setSelectedProduct(selectedProduct?.name === p.name ? null : p)}
                  style={{ background: "white", borderRadius: 10, padding: "14px 16px", cursor: "pointer", boxShadow: "0 1px 4px rgba(0,0,0,0.07)", borderLeft: `4px solid ${p.color}`, transition: "box-shadow 0.15s", outline: selectedProduct?.name === p.name ? `2px solid ${p.color}` : "none" }}>
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start" }}>
                    <div>
                      <div style={{ fontWeight: 700, fontSize: 15, color: p.color }}>{p.name}</div>
                      <div style={{ fontSize: 11, color: "#888" }}>{p.generic}</div>
                    </div>
                    <div style={{ textAlign: "right" }}>
                      <div style={{ fontWeight: 700, fontSize: 15 }}>${(p.revenue2025 / 1000).toFixed(2)}B</div>
                      <div style={{ fontSize: 11, color: p.growth.startsWith("+") ? "#2a9d8f" : "#e76f51" }}>{p.growth}</div>
                    </div>
                  </div>
                  <div style={{ marginTop: 8, fontSize: 12, color: "#555" }}>{p.indication}</div>
                  {selectedProduct?.name === p.name && (
                    <div style={{ marginTop: 10, paddingTop: 10, borderTop: "1px solid #eee", fontSize: 12, color: "#444", lineHeight: 1.5 }}>
                      {p.note}
                    </div>
                  )}
                </div>
              ))}
            </div>

            {/* Pipeline summary */}
            <div style={{ marginBottom: 12, fontSize: 13, fontWeight: 700, color: "#333", textTransform: "uppercase", letterSpacing: 1 }}>
              🔬 Pipeline Highlights (8 programs shown)
            </div>
            <div style={{ display: "grid", gridTemplateColumns: "repeat(2, 1fr)", gap: 10 }}>
              {pipelineProducts.map(p => (
                <div key={p.name} onClick={() => setSelectedProduct(selectedProduct?.name === p.name ? null : p)}
                  style={{ background: "white", borderRadius: 10, padding: "12px 14px", cursor: "pointer", boxShadow: "0 1px 4px rgba(0,0,0,0.07)", borderLeft: `4px solid ${p.color}`, outline: selectedProduct?.name === p.name ? `2px solid ${p.color}` : "none" }}>
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                    <div style={{ fontWeight: 700, fontSize: 13, color: p.color }}>{p.name}</div>
                    <div style={{ fontSize: 10, fontWeight: 600, background: p.color + "22", color: p.color, padding: "2px 8px", borderRadius: 20 }}>
                      {p.phase}{p.partner ? ` · ${p.partner}` : ""}
                    </div>
                  </div>
                  <div style={{ fontSize: 11, color: "#666", marginTop: 4 }}>{p.indication}</div>
                  {selectedProduct?.name === p.name && (
                    <div style={{ marginTop: 10, paddingTop: 8, borderTop: "1px solid #eee", fontSize: 11, color: "#444", lineHeight: 1.5 }}>
                      <div style={{ marginBottom: 4 }}><strong>Timeline:</strong> {p.timeline}</div>
                      {p.note}
                    </div>
                  )}
                </div>
              ))}
            </div>
            <div style={{ marginTop: 8, fontSize: 11, color: "#aaa", textAlign: "center" }}>Tap any card to expand details</div>
          </div>
        )}

        {/* REVENUE TAB */}
        {activeTab === "revenue" && (
          <div>
            <div style={{ background: "white", borderRadius: 12, padding: 20, boxShadow: "0 1px 4px rgba(0,0,0,0.07)", marginBottom: 16 }}>
              <div style={{ fontSize: 13, fontWeight: 700, color: "#333", marginBottom: 16 }}>2025 Revenue by Product ($M)</div>
              {approvedProducts.map(p => {
                const pct = (p.revenue2025 / totalRevenue) * 100;
                return (
                  <div key={p.name} style={{ marginBottom: 16 }}>
                    <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 4 }}>
                      <div>
                        <span style={{ fontWeight: 700, color: p.color }}>{p.name}</span>
                        <span style={{ fontSize: 11, color: "#888", marginLeft: 8 }}>{p.indication}</span>
                      </div>
                      <div style={{ fontWeight: 700, fontSize: 13 }}>${p.revenue2025.toLocaleString()}M <span style={{ fontSize: 11, color: p.growth.startsWith("+") ? "#2a9d8f" : "#e76f51" }}>({p.growth})</span></div>
                    </div>
                    <div style={{ background: "#f0f0f0", borderRadius: 6, height: 14, overflow: "hidden" }}>
                      <div style={{ width: `${pct}%`, background: p.color, height: "100%", borderRadius: 6, transition: "width 0.5s" }} />
                    </div>
                    <div style={{ fontSize: 11, color: "#aaa", marginTop: 2 }}>{pct.toFixed(1)}% of total revenue</div>
                  </div>
                );
              })}
            </div>

            <div style={{ background: "white", borderRadius: 12, padding: 20, boxShadow: "0 1px 4px rgba(0,0,0,0.07)" }}>
              <div style={{ fontSize: 13, fontWeight: 700, color: "#333", marginBottom: 12 }}>2026 Revenue Guidance</div>
              {[
                { label: "Total Net Product Revenue", value: "$4.9B – $5.3B", growth: "+64–77% vs 2025", color: "#1a3a5c" },
                { label: "TTR Franchise (AMVUTTRA + ONPATTRO)", value: "$4.4B – $4.7B", growth: "~83% growth at midpoint", color: COLORS.ttr },
                { label: "Rare Disease Franchise", value: "Remainder", growth: "Continued steady growth", color: COLORS.rare },
              ].map(g => (
                <div key={g.label} style={{ display: "flex", justifyContent: "space-between", alignItems: "center", padding: "10px 0", borderBottom: "1px solid #f0f0f0" }}>
                  <div>
                    <div style={{ fontWeight: 600, fontSize: 13, color: g.color }}>{g.label}</div>
                    <div style={{ fontSize: 11, color: "#888" }}>{g.growth}</div>
                  </div>
                  <div style={{ fontWeight: 700, fontSize: 14, color: "#333" }}>{g.value}</div>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* PIPELINE TAB */}
        {activeTab === "pipeline" && (
          <div>
            <div style={{ background: "white", borderRadius: 12, padding: 20, boxShadow: "0 1px 4px rgba(0,0,0,0.07)", marginBottom: 16 }}>
              <div style={{ fontSize: 13, fontWeight: 700, color: "#333", marginBottom: 16 }}>Pipeline Stage Overview</div>

              {/* Phase swimlanes */}
              {[
                { label: "Phase 3", programs: pipelineProducts.filter(p => p.phaseNum === 3) },
                { label: "Phase 1/2", programs: pipelineProducts.filter(p => p.phaseNum === 1.5) },
                { label: "Phase 2", programs: pipelineProducts.filter(p => p.phaseNum === 2) },
                { label: "Phase 1", programs: pipelineProducts.filter(p => p.phaseNum === 1) },
              ].map(row => row.programs.length > 0 && (
                <div key={row.label} style={{ marginBottom: 16 }}>
                  <div style={{ fontSize: 11, fontWeight: 700, color: "#888", textTransform: "uppercase", letterSpacing: 1, marginBottom: 8 }}>{row.label}</div>
                  <div style={{ display: "flex", flexWrap: "wrap", gap: 8 }}>
                    {row.programs.map(p => (
                      <div key={p.name} onClick={() => setSelectedProduct(selectedProduct?.name === p.name ? null : p)}
                        style={{ background: p.color + "15", border: `1.5px solid ${p.color}`, borderRadius: 8, padding: "8px 12px", cursor: "pointer", minWidth: 140 }}>
                        <div style={{ fontWeight: 700, fontSize: 13, color: p.color }}>{p.name}</div>
                        <div style={{ fontSize: 10, color: "#555", marginTop: 2 }}>{p.area}{p.partner ? ` · ${p.partner}` : ""}</div>
                        <div style={{ fontSize: 10, color: "#777", marginTop: 2 }}>{p.indication.length > 30 ? p.indication.slice(0, 30) + "…" : p.indication}</div>
                        {selectedProduct?.name === p.name && (
                          <div style={{ marginTop: 8, paddingTop: 8, borderTop: `1px solid ${p.color}40`, fontSize: 11, color: "#333", lineHeight: 1.5 }}>
                            <div><strong>Timeline:</strong> {p.timeline}</div>
                            <div style={{ marginTop: 4 }}>{p.note}</div>
                          </div>
                        )}
                      </div>
                    ))}
                  </div>
                </div>
              ))}
            </div>

            {/* Therapeutic area legend */}
            <div style={{ background: "white", borderRadius: 12, padding: 16, boxShadow: "0 1px 4px rgba(0,0,0,0.07)" }}>
              <div style={{ fontSize: 12, fontWeight: 700, color: "#333", marginBottom: 10 }}>Therapeutic Areas</div>
              <div style={{ display: "flex", flexWrap: "wrap", gap: 10 }}>
                {[
                  { label: "TTR / Approved", color: COLORS.ttr },
                  { label: "Rare / Approved", color: COLORS.rare },
                  { label: "TTR Pipeline", color: COLORS.pipeline_ttr },
                  { label: "Cardiovascular", color: COLORS.pipeline_cv },
                  { label: "Neurology", color: COLORS.pipeline_neuro },
                  { label: "Metabolic", color: COLORS.pipeline_metabolic },
                  { label: "Other", color: COLORS.pipeline_other },
                ].map(l => (
                  <div key={l.label} style={{ display: "flex", alignItems: "center", gap: 6, fontSize: 12, color: "#555" }}>
                    <div style={{ width: 10, height: 10, borderRadius: 3, background: l.color }} />
                    {l.label}
                  </div>
                ))}
              </div>
              <div style={{ marginTop: 12, fontSize: 11, color: "#aaa", lineHeight: 1.6 }}>
                Alnylam has 25+ programs in active clinical development. Alnylam 2030 targets 40+ clinical programs and delivery to 10 tissue types by 2030. Tap any pipeline card to expand details.
              </div>
            </div>
          </div>
        )}

      </div>
    </div>
  );
}
