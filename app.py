"""
app.py
------
ATTR-CM HCP Opportunity Scoring Model — Streamlit Application

Reads:  data/processed_hcps.csv  (output of pipeline.py)
Deploy: streamlit run app.py
Share:  Streamlit Community Cloud (share.streamlit.io)
"""

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

# ---------------------------------------------------------------------------
# Page config
# ---------------------------------------------------------------------------

st.set_page_config(
    page_title="ATTR-CM HCP Opportunity Model",
    page_icon="🫀",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

SEGMENT_COLORS = {
    "Unaware": "#d62728",
    "Awakening": "#ff7f0e",
    "Active Diagnoser": "#1f77b4",
    "Established": "#2ca02c",
}

SEGMENT_ORDER = ["Unaware", "Awakening", "Active Diagnoser", "Established"]

SCORE_TIER_ORDER = ["Top 10%", "Top 25%", "Top 50%", "Lower 50%"]

DATA_VINTAGE_NOTE = (
    "CMS Medicare Part B & Part D data vintage: 2023. "
    "AMVUTTRA's ATTR-CM approval (March 2025) is not reflected. "
    "Tafamidis prescribing is visible and serves as the proxy for 'Established' HCPs. "
    "All figures represent Medicare beneficiaries only (~80% of ATTR-CM patients)."
)


# ---------------------------------------------------------------------------
# Data loading
# ---------------------------------------------------------------------------

@st.cache_data(show_spinner="Loading HCP data...")
def load_data() -> pd.DataFrame:
    import pathlib
    path = pathlib.Path(__file__).parent / "data" / "processed_hcps.csv"
    if not path.exists():
        st.error(
            "**processed_hcps.csv not found.**\n\n"
            "Run the data pipeline first:\n"
            "```\npython download_data.py\npython pipeline.py\n```"
        )
        st.stop()

    df = pd.read_csv(path, dtype={"npi": str, "zip": str})

    # Ensure expected columns exist with sensible defaults
    for col in ["echo_benes", "pyp_benes_adj", "pyp_benes_raw", "redflag_volume",
                "tafamidis_benes", "pacemaker_benes", "tavr_benes"]:
        if col not in df.columns:
            df[col] = 0

    df["pyp_imputed"] = df["pyp_imputed"].astype(str).str.lower() == "true"
    df["screening_rate"] = pd.to_numeric(df.get("screening_rate"), errors="coerce")
    df["opportunity_score"] = pd.to_numeric(df["opportunity_score"], errors="coerce").fillna(0)
    df["segment"] = df["segment"].fillna("Unaware")
    df["state"] = df["state"].fillna("Unknown").str.upper()

    return df


# ---------------------------------------------------------------------------
# Sidebar filters
# ---------------------------------------------------------------------------

def render_sidebar(df: pd.DataFrame) -> pd.DataFrame:
    st.sidebar.markdown(
        "<div style='font-size:13px;font-weight:700;color:#1a3a5c;letter-spacing:1px;"
        "text-transform:uppercase;margin-bottom:12px;'>ATTR-CM Model</div>",
        unsafe_allow_html=True,
    )
    st.sidebar.markdown("## Filters")

    # State filter
    all_states = sorted(df["state"].dropna().unique())
    selected_states = st.sidebar.multiselect(
        "State", options=all_states, default=[], placeholder="All states"
    )

    # Specialty
    all_specs = sorted(df["specialty"].dropna().unique())
    selected_specs = st.sidebar.multiselect(
        "Specialty", options=all_specs, default=[], placeholder="All specialties"
    )

    # Segment
    available_segments = [s for s in SEGMENT_ORDER if s in df["segment"].unique()]
    selected_segments = st.sidebar.multiselect(
        "Physician Segment",
        options=available_segments,
        default=available_segments,
    )

    # Score tier
    available_tiers = [t for t in SCORE_TIER_ORDER if t in df["score_tier"].unique()]
    selected_tiers = st.sidebar.multiselect(
        "Score Tier",
        options=available_tiers,
        default=available_tiers,
    )

    # PYP-naive toggle
    pyp_naive_only = st.sidebar.toggle("PYP-naive only (zero confirmed scans)", value=False)

    # Imputed results toggle
    exclude_imputed = st.sidebar.toggle(
        "Exclude imputed results",
        value=False,
        help="When on, removes Awakening providers whose PYP count was CMS-suppressed and imputed at 5. Shows confirmed-only data.",
    )

    # Min echo volume
    max_echo = int(df["echo_benes"].quantile(0.99))
    min_echo = st.sidebar.slider(
        "Min echo patient volume", min_value=0, max_value=max_echo, value=0, step=10
    )

    # Apply filters
    mask = pd.Series(True, index=df.index)
    if selected_states:
        mask &= df["state"].isin(selected_states)
    if selected_specs:
        mask &= df["specialty"].isin(selected_specs)
    if selected_segments:
        mask &= df["segment"].isin(selected_segments)
    if selected_tiers:
        mask &= df["score_tier"].isin(selected_tiers)
    if pyp_naive_only:
        mask &= (df["pyp_benes_raw"] == 0) & (~df["pyp_imputed"].astype(bool))
    if exclude_imputed:
        mask &= ~df["pyp_imputed"].astype(bool)
    mask &= df["echo_benes"] >= min_echo

    filtered = df[mask].copy()

    st.sidebar.markdown("---")
    st.sidebar.metric("HCPs shown", f"{len(filtered):,}", f"of {len(df):,} total")

    return filtered


# ---------------------------------------------------------------------------
# KPI strip
# ---------------------------------------------------------------------------

def render_kpis(filtered: pd.DataFrame, total: pd.DataFrame):
    cols = st.columns(5)
    with cols[0]:
        st.metric("HCPs in view", f"{len(filtered):,}")
    with cols[1]:
        n_unaware = (filtered["segment"] == "Unaware").sum()
        st.metric("Unaware", f"{n_unaware:,}", help="High echo volume, zero PYP scans")
    with cols[2]:
        n_awaken = (filtered["segment"] == "Awakening").sum()
        st.metric("Awakening", f"{n_awaken:,}", help="Low PYP volume (suppressed 1–10 est.)")
    with cols[3]:
        avg_screen = filtered["screening_rate"].dropna()
        val = f"{avg_screen.median()*100:.1f}%" if len(avg_screen) else "N/A"
        st.metric(
            "Median screening rate",
            val,
            help="PYP patients ÷ Echo patients. Awakening providers use imputed value of 5 — toggle 'Exclude Imputed Results' in the sidebar for confirmed-only rates.",
        )
    with cols[4]:
        avg_score = filtered["opportunity_score"].mean()
        st.metric("Avg opportunity score", f"{avg_score:.0f}", help="0–100; higher = more opportunity")


# ---------------------------------------------------------------------------
# Tab 1: Map
# ---------------------------------------------------------------------------

def render_map_tab(filtered: pd.DataFrame):
    st.subheader("Geographic Opportunity Map")

    col_left, col_right = st.columns([3, 1])
    with col_right:
        show_points = st.toggle("Show HCP markers", value=False)
        map_metric = st.selectbox(
            "State color = ",
            ["Mean opportunity score (top HCPs)", "Count of Unaware HCPs", "Count of Active Diagnosers"],
        )

    # --- Choropleth layer: state-level aggregate ---
    state_agg = (
        filtered.groupby("state")
        .apply(lambda g: pd.Series({
            "mean_score_top": g.nlargest(50, "opportunity_score")["opportunity_score"].mean(),
            "n_unaware": (g["segment"] == "Unaware").sum(),
            "n_active": (g["segment"] == "Active Diagnoser").sum(),
            "n_total": len(g),
            "median_screening": g["screening_rate"].median(),
        }))
        .reset_index()
    )

    metric_col = {
        "Mean opportunity score (top HCPs)": ("mean_score_top", "Opportunity Score<br>(top 50 HCPs avg)"),
        "Count of Unaware HCPs": ("n_unaware", "# Unaware HCPs"),
        "Count of Active Diagnosers": ("n_active", "# Active Diagnosers"),
    }[map_metric]

    fig = go.Figure()

    fig.add_trace(go.Choropleth(
        locations=state_agg["state"],
        z=state_agg[metric_col[0]],
        locationmode="USA-states",
        colorscale=[[0, "#cfe2f3"], [0.5, "#1a6b9a"], [1, "#0d2b45"]],
        colorbar=dict(title=metric_col[1], x=1.0, len=0.8),
        hovertemplate=(
            "<b>%{location}</b><br>"
            + metric_col[1] + ": %{z:.1f}<br>"
            "<extra></extra>"
        ),
        name="State",
    ))

    # --- Scatter layer: individual HCP points ---
    if show_points and len(filtered) > 0:
        # Cap at 5000 points for performance; sample if larger
        plot_df = filtered.dropna(subset=["lat", "lon"])
        if len(plot_df) > 5000:
            plot_df = plot_df.nlargest(5000, "opportunity_score")

        for seg in SEGMENT_ORDER:
            seg_df = plot_df[plot_df["segment"] == seg]
            if len(seg_df) == 0:
                continue

            # Marker size proportional to echo volume (capped for readability)
            echo = seg_df["echo_benes"].fillna(0)
            p95 = echo.quantile(0.95)
            denom = p95 if p95 > 0 else 1
            sizes = np.clip(echo / denom * 12, 3, 16)

            fig.add_trace(go.Scattergeo(
                lon=seg_df["lon"],
                lat=seg_df["lat"],
                mode="markers",
                marker=dict(
                    size=sizes,
                    color=SEGMENT_COLORS[seg],
                    opacity=0.75,
                    line=dict(width=0.5, color="white"),
                ),
                name=seg,
                hovertemplate=(
                    "<b>%{customdata[0]}</b><br>"
                    "Specialty: %{customdata[1]}<br>"
                    "City: %{customdata[2]}, %{customdata[3]}<br>"
                    "Segment: " + seg + "<br>"
                    "Score: %{customdata[4]:.0f}<br>"
                    "Echo patients: %{customdata[5]:,}<br>"
                    "PYP patients: %{customdata[6]}<br>"
                    "Screening rate: %{customdata[7]}<br>"
                    "<extra></extra>"
                ),
                customdata=np.column_stack([
                    seg_df["provider_name"].fillna("Unknown"),
                    seg_df["specialty"].fillna(""),
                    seg_df["city"].fillna(""),
                    seg_df["state"].fillna(""),
                    seg_df["opportunity_score"].round(1),
                    seg_df["echo_benes"],
                    seg_df.apply(
                        lambda r: f"{int(r['pyp_benes_adj'])} (est.)" if r["pyp_imputed"] else str(int(r["pyp_benes_adj"])),
                        axis=1,
                    ),
                    seg_df["screening_rate"].apply(
                        lambda x: f"{x*100:.1f}%" if pd.notna(x) else "N/A"
                    ),
                ]),
            ))

    fig.update_layout(
        geo=dict(
            scope="usa",
            projection_type="albers usa",
            showlakes=True, lakecolor="rgb(240,248,255)",
            bgcolor="#f5f7fa",
        ),
        height=580,
        margin=dict(l=0, r=0, t=10, b=0),
        legend=dict(
            orientation="h",
            yanchor="bottom", y=-0.08,
            xanchor="center", x=0.5,
            title="Segment",
        ),
        paper_bgcolor="#f5f7fa",
        plot_bgcolor="#f5f7fa",
    )

    st.plotly_chart(fig, use_container_width=True)

    if show_points and len(filtered) > 5000:
        st.caption(
            f"Showing top 5,000 HCPs by opportunity score out of {len(filtered):,} in current filter. "
            "Narrow the sidebar filters to see all."
        )


# ---------------------------------------------------------------------------
# Tab 2: HCP Table
# ---------------------------------------------------------------------------

def render_table_tab(filtered: pd.DataFrame):
    st.subheader("Ranked HCP Table")

    col1, col2 = st.columns([2, 1])
    with col1:
        sort_col = st.selectbox(
            "Sort by",
            ["opportunity_score", "echo_benes", "pyp_benes_adj", "screening_rate",
             "redflag_volume", "tafamidis_benes"],
            format_func=lambda c: {
                "opportunity_score": "Opportunity Score",
                "echo_benes": "Echo Patients",
                "pyp_benes_adj": "PYP Patients",
                "screening_rate": "Screening Rate",
                "redflag_volume": "Red-flag Volume",
                "tafamidis_benes": "Tafamidis Rx Patients",
            }.get(c, c),
        )
    with col2:
        sort_asc = st.toggle("Ascending", value=False)

    display = filtered.sort_values(sort_col, ascending=sort_asc).head(500).copy()

    # Format for display
    display["Screening Rate"] = display["screening_rate"].apply(
        lambda x: f"{x*100:.1f}%" if pd.notna(x) else "—"
    )
    display["PYP Patients"] = display.apply(
        lambda r: f"{int(r['pyp_benes_adj'])} ({'est.' if r['pyp_imputed'] else 'confirmed'})",
        axis=1,
    )
    display["Score"] = display["opportunity_score"].round(1)

    display_cols = {
        "rank": "Rank",
        "provider_name": "Provider",
        "specialty": "Specialty",
        "city": "City",
        "state": "State",
        "segment": "Segment",
        "Score": "Score",
        "score_tier": "Tier",
        "echo_benes": "Echo Pts",
        "PYP Patients": "PYP Pts",
        "Screening Rate": "Screen Rate",
        "redflag_volume": "Red-flag Vol",
        "tafamidis_benes": "Tafamidis Pts",
    }

    display = display.rename(columns=display_cols)
    show_cols = [v for v in display_cols.values() if v in display.columns]

    st.dataframe(
        display[show_cols],
        use_container_width=True,
        height=500,
        column_config={
            "Score": st.column_config.ProgressColumn(
                "Score", min_value=0, max_value=100, format="%.1f"
            ),
            "Segment": st.column_config.TextColumn("Segment", width="small"),
            "Tier": st.column_config.TextColumn("Tier", width="small"),
        },
    )

    if len(filtered) > 500:
        st.caption(f"Showing top 500 of {len(filtered):,}. Apply sidebar filters to narrow.")

    # Export
    csv_bytes = filtered.to_csv(index=False).encode()
    st.download_button(
        "Download full filtered list as CSV",
        data=csv_bytes,
        file_name="attr_cm_hcp_opportunity.csv",
        mime="text/csv",
    )


# ---------------------------------------------------------------------------
# Tab 3: Funnel
# ---------------------------------------------------------------------------

def render_funnel_tab(filtered: pd.DataFrame):
    st.subheader("Diagnostic Funnel — Filtered Population")

    col_main, col_detail = st.columns([3, 2])

    with col_main:
        # Aggregate funnel metrics across filtered population.
        # Start from echo patients — the red-flag population proxy.
        # redflag_volume (echo + pacemaker + TAVR) is excluded as the top bar
        # because it double-counts patients who received multiple procedures.
        total_echo = int(filtered["echo_benes"].sum())
        total_pyp = int(filtered["pyp_benes_adj"].sum())
        total_tafa = int(filtered["tafamidis_benes"].sum())

        funnel_values = [total_echo, total_pyp, total_tafa]

        funnel_labels = [
            "Echo Patients<br>(ATTR-CM Suspect Population)",
            "PYP Scan Patients<br>(Bone Scintigraphy Ordered)",
            "Tafamidis Rx Patients<br>(ATTR-CM Treatment Proxy)",
        ]

        fig_funnel = go.Figure(go.Funnel(
            y=funnel_labels,
            x=funnel_values,
            textposition="inside",
            textinfo="value+percent initial",
            marker=dict(
                color=["#1a3a5c", "#1a6b9a", "#2a9d8f"],
                line=dict(width=1, color="white"),
            ),
            connector=dict(line=dict(color="#aaa", width=1)),
        ))

        fig_funnel.update_layout(
            height=400,
            margin=dict(l=10, r=10, t=20, b=10),
            paper_bgcolor="#f5f7fa",
            plot_bgcolor="#f5f7fa",
            font=dict(size=12),
        )

        st.plotly_chart(fig_funnel, use_container_width=True)

        # Screening rate callout
        if total_echo > 0:
            sr = total_pyp / total_echo * 100
            st.info(
                f"**Aggregate screening rate: {sr:.2f}%** — "
                f"across the filtered {len(filtered):,} HCPs, "
                f"only {sr:.1f} PYP scans were ordered per 100 echo patients. "
                f"The opportunity to close this gap represents the core commercial thesis."
            )

    with col_detail:
        # Segment breakdown bar
        seg_counts = filtered["segment"].value_counts().reindex(SEGMENT_ORDER, fill_value=0)
        seg_df = pd.DataFrame({
            "Segment": seg_counts.index,
            "Count": seg_counts.values,
            "Color": [SEGMENT_COLORS[s] for s in seg_counts.index],
        })

        fig_seg = px.bar(
            seg_df, y="Segment", x="Count",
            orientation="h",
            color="Segment",
            color_discrete_map=SEGMENT_COLORS,
            title="Segment Breakdown",
            text="Count",
        )
        fig_seg.update_traces(textposition="outside")
        fig_seg.update_layout(
            showlegend=False, height=280,
            margin=dict(l=0, r=20, t=40, b=10),
            paper_bgcolor="#f5f7fa",
            plot_bgcolor="#f5f7fa",
            yaxis=dict(categoryorder="array", categoryarray=SEGMENT_ORDER[::-1]),
        )
        st.plotly_chart(fig_seg, use_container_width=True)

        # Funnel stage interpretation
        st.markdown("""
**Funnel Stage Interpretation**

| Stage | Intervention |
|-------|-------------|
| **Unaware** | Education on ATTR-CM prevalence & PYP scan utility |
| **Awakening** | Reinforce diagnostic pathway; support for next scan |
| **Active Diagnoser** | Connect to AMVUTTRA; treatment initiation support |
| **Established** | Retention; silencer vs. stabilizer dialogue |
""")

    # Screening rate distribution
    st.markdown("---")
    st.markdown("#### Screening Rate Distribution")

    min_echo_hist = st.select_slider(
        "Min echo volume for this chart",
        options=[11, 25, 50, 100, 200],
        value=50,
        help=(
            "Low echo volumes (11–30) produce jagged, gap-filled distributions because "
            "screening rate = pyp/echo is a ratio of two small integers — the attractor "
            "values cluster at specific fractions with unavoidable gaps between them. "
            "Filtering to higher echo volumes gives a smoother, more interpretable distribution."
        ),
    )

    sr_data = (
        filtered[filtered["echo_benes"] >= min_echo_hist]["screening_rate"].dropna() * 100
    )

    if len(sr_data) > 0:
        fig_hist = px.histogram(
            sr_data, x=sr_data,
            nbins=50,
            labels={"x": "Screening Rate (%)"},
            color_discrete_sequence=["#1a6b9a"],
            title=f"PYP Screening Rate Distribution — {len(sr_data):,} HCPs with ≥ {min_echo_hist} echo patients",
        )
        fig_hist.add_vline(
            x=float(sr_data.median()),
            line_dash="dash", line_color="#d62728",
            annotation_text=f"Median: {sr_data.median():.1f}%",
            annotation_position="top right",
        )
        fig_hist.update_layout(
            height=300,
            margin=dict(l=0, r=0, t=40, b=10),
            paper_bgcolor="#f5f7fa",
            plot_bgcolor="white",
        )
        st.plotly_chart(fig_hist, use_container_width=True)
        st.caption(
            "Gaps at low echo volumes are a mathematical artifact of the CMS suppression "
            "threshold: both PYP and echo counts must be integers ≥ 11, so the rate can "
            "only take discrete fractional values. Increase the echo volume threshold above "
            "to reduce this effect."
        )
    else:
        st.info(f"No HCPs with ≥ {min_echo_hist} echo patients in current filter.")


# ---------------------------------------------------------------------------
# Main app
# ---------------------------------------------------------------------------
# Tab 4: Methodology
# ---------------------------------------------------------------------------

CPT_TABLE = [
    ("78300", "Bone scintigraphy, whole body",           "PYP scan proxy — primary ATTR-CM diagnostic test"),
    ("78305", "Bone scintigraphy, multiple areas",        "PYP scan proxy"),
    ("78315", "Bone scintigraphy, 3-phase study",         "PYP scan proxy"),
    ("93306", "Echocardiography with Doppler",            "Echo volume — red-flag population proxy"),
    ("93307", "Echocardiography without Doppler",         "Echo volume"),
    ("93308", "Echocardiography, follow-up",              "Echo volume"),
    ("33206", "Pacemaker insertion, single chamber",      "Conduction disease red flag"),
    ("33207", "Pacemaker insertion, dual chamber",        "Conduction disease red flag"),
    ("33208", "Pacemaker insertion, biventricular",       "Conduction disease red flag"),
    ("33361–33366", "TAVR (transcatheter aortic valve)",  "Aortic stenosis / ATTR-CM comorbidity"),
    ("33405", "Surgical aortic valve replacement",        "Aortic stenosis red flag"),
    ("64721", "Carpal tunnel release",                    "Extracardiac red flag (geographic signal only)"),
]


def render_methodology_tab(df: pd.DataFrame):
    # ------------------------------------------------------------------ #
    # Section 1: Data Sources                                             #
    # ------------------------------------------------------------------ #
    st.subheader("Data Sources")
    st.caption("This prototype is built entirely on free public CMS datasets. All three are available at no cost from data.cms.gov and download.cms.gov.")

    c1, c2, c3 = st.columns(3)
    with c1:
        st.markdown(
            "<div style='background:#e8f4fd;border-left:4px solid #1a6b9a;padding:12px 14px;border-radius:6px;'>"
            "<div style='font-weight:700;color:#1a3a5c;font-size:13px;'>CMS Part B PUF</div>"
            "<div style='font-size:11px;color:#555;margin-top:4px;'>2023 · ~4 GB · Annual</div>"
            "<div style='font-size:12px;color:#333;margin-top:8px;'>Physician-level Medicare billing by CPT code. "
            "The backbone of the model — source of all procedure volumes and patient counts.</div>"
            "</div>",
            unsafe_allow_html=True,
        )
    with c2:
        st.markdown(
            "<div style='background:#e8f4fd;border-left:4px solid #1a6b9a;padding:12px 14px;border-radius:6px;'>"
            "<div style='font-weight:700;color:#1a3a5c;font-size:13px;'>NPPES NPI Registry</div>"
            "<div style='font-size:11px;color:#555;margin-top:4px;'>Monthly · ~8 GB · Full replacement</div>"
            "<div style='font-size:12px;color:#333;margin-top:8px;'>Every licensed US provider with specialty, "
            "address, and group affiliation. Required to filter to cardiologists and place HCPs on the map.</div>"
            "</div>",
            unsafe_allow_html=True,
        )
    with c3:
        st.markdown(
            "<div style='background:#e8f4fd;border-left:4px solid #1a6b9a;padding:12px 14px;border-radius:6px;'>"
            "<div style='font-weight:700;color:#1a3a5c;font-size:13px;'>CMS Part D Prescriber</div>"
            "<div style='font-size:11px;color:#555;margin-top:4px;'>2023 · ~1.5 GB · Annual</div>"
            "<div style='font-size:12px;color:#333;margin-top:8px;'>Drug-level prescribing by physician. Used "
            "solely to identify tafamidis prescribers (Vyndaqel/Vyndamax) as the Established segment proxy.</div>"
            "</div>",
            unsafe_allow_html=True,
        )

    st.markdown("<div style='margin-top:12px;'></div>", unsafe_allow_html=True)

    with st.expander("CMS Part B PUF — detail"):
        st.markdown(
            "The **Part B Physician & Other Supplier Public Use File** contains one row per provider "
            "per HCPCS/CPT code billed to Medicare in a given year. The critical field is `Tot_Benes` — "
            "the number of **distinct Medicare beneficiaries** who received that procedure from that provider. "
            "This enables per-patient rate calculations (e.g., PYP scans per echo patient) rather than raw "
            "volume counts, which is materially more informative for segmentation.\n\n"
            "**Specialty filter applied:** Only cardiology, internal medicine, geriatric medicine, and heart "
            "failure specialists are included in the scored population. Nuclear medicine, radiology, and "
            "orthopedic surgery are excluded — bone scan CPT codes from those specialties are overwhelmingly "
            "oncology or orthopedic in context, not cardiac amyloidosis.\n\n"
            "**CPT codes extracted:**"
        )
        cpt_df = pd.DataFrame(CPT_TABLE, columns=["CPT Code", "Description", "Signal Role"])
        st.dataframe(cpt_df, use_container_width=True, hide_index=True)
        st.markdown(
            "**Known limitation:** Cardiologists typically *order* PYP scans but nuclear medicine "
            "departments *perform and bill* for them. The ordering cardiologist's NPI often does not "
            "appear in Part B for the scan — meaning cardiologist-level PYP counts likely understate "
            "true screening awareness. This is an unavoidable constraint of public billing data."
        )

    with st.expander("NPPES NPI Registry — detail"):
        st.markdown(
            "The **National Plan and Provider Enumeration System** registry contains every NPI "
            "ever assigned in the United States, including provider name, credential, specialty "
            "taxonomy code, and practice address. It is the spine dataset for joining all other "
            "HCP-level data sources.\n\n"
            "**Join key:** NPI (1:1 join to Part B). Only Type 1 individual NPIs are retained; "
            "organizational Type 2 NPIs are excluded from the scored population.\n\n"
            "**Specialty mapping:** NPPES uses NUCC Healthcare Provider Taxonomy codes "
            "(e.g., `207RC0000X` = Cardiology). The pipeline maps these to readable specialty "
            "labels and filters to the included specialties before scoring.\n\n"
            "**Known limitation:** The monthly file reflects current registrations. Providers who "
            "changed practices since billing the 2023 Part B data may show updated addresses "
            "that don't match where they were practicing during the data period."
        )

    with st.expander("CMS Part D Prescriber — detail"):
        st.markdown(
            "The **Part D Prescriber by Provider and Drug** file contains drug-level prescribing "
            "counts for every Medicare Part D physician. It is used here for a single purpose: "
            "identifying tafamidis prescribers.\n\n"
            "**Tafamidis** (brand names Vyndaqel 20 mg, Vyndamax 61 mg) is the only oral "
            "ATTR-CM stabilizer and has been approved since 2019, giving four years of prescribing "
            "history in the 2023 data. Any cardiologist with tafamidis Part D billing has already "
            "crossed the diagnostic threshold for ATTR-CM — they are the **Established** segment.\n\n"
            "**Critical limitation:** AMVUTTRA (vutrisiran) is administered as a subcutaneous "
            "injection in a clinical setting and is reimbursed under **Medicare Part B** as a "
            "medical benefit, not Part D. It therefore does not appear in this dataset at all. "
            "The absence of AMVUTTRA in the data is a known gap, not an oversight — it reflects "
            "the fact that this prototype uses 2023 data predating AMVUTTRA's ATTR-CM approval "
            "(March 2025) and the Part B/D billing structure."
        )

    st.markdown("---")

    # ------------------------------------------------------------------ #
    # Section 2: Scoring Model                                            #
    # ------------------------------------------------------------------ #
    st.subheader("Scoring Model")

    st.markdown(
        "**Opportunity Score (0–100)** is a weighted composite of three features, each "
        "percentile-ranked within the scored specialty population:\n\n"
        "| Component | Weight | Rationale |\n"
        "|-----------|--------|-----------|\n"
        "| Echo patient volume | 35% | Proxy for red-flag patient panel size — high echo volume = more ATTR-CM suspects |\n"
        "| Diagnostic gap | 45% | Inverse of PYP screening rate — the core commercial thesis |\n"
        "| Red-flag breadth | 20% | Pacemaker + TAVR + valve replacement patients — conduction disease and aortic stenosis co-morbidity |\n\n"
        "Weights are illustrative. A production model would calibrate these against a labeled "
        "dataset of confirmed ATTR-CM diagnosers vs. non-diagnosers."
    )

    st.markdown(
        "**Physician Segmentation:**\n\n"
        "| Segment | Definition | Commercial Implication |\n"
        "|---------|------------|------------------------|\n"
        "| Unaware | Zero PYP scans, no tafamidis | Education on ATTR-CM prevalence and PYP scan utility |\n"
        "| Awakening | PYP count CMS-suppressed (1–10 est.) | Reinforce diagnostic pathway; support for next scan |\n"
        "| Active Diagnoser | PYP volume ≥ 11 **and** echo volume ≥ 11, no tafamidis | Connect to AMVUTTRA; treatment initiation support |\n"
        "| Established | Tafamidis prescriber | Retention; silencer vs. stabilizer dialogue |\n\n"
        "**CMS Suppression:** Counts below 11 are suppressed to zero in the published data. "
        "Awakening providers are flagged via the `pyp_imputed` column and their PYP count is "
        "imputed at 5 to preserve a small positive screening rate signal. "
        "Use the **Exclude Imputed Results** sidebar toggle to remove Awakening providers from "
        "all views and see confirmed-only data.\n\n"
        "**Attribution gap — Active Diagnoser is likely undercounted:** In clinical practice, "
        "cardiologists *order* PYP scans but the nuclear medicine department *performs and bills* "
        "for them. The billing NPI in Part B is therefore often the nuclear medicine physician, "
        "not the ordering cardiologist. As a result, most cardiologists who are actively screening "
        "for ATTR-CM will show zero PYP volume in this data and be classified as Awakening rather "
        "than Active Diagnoser. The Active Diagnoser segment as defined here captures the subset "
        "of physicians (often internists or electrophysiologists in smaller practices) where the "
        "ordering and billing NPI happen to coincide. In a production system using commercial "
        "claims data with referral linkage, this attribution problem is resolved and the Active "
        "Diagnoser population would be substantially larger."
    )

    st.markdown("---")

    # ------------------------------------------------------------------ #
    # Section 3: Known Limitations                                        #
    # ------------------------------------------------------------------ #
    st.subheader("Known Limitations")
    st.markdown(
        "- **Suppression threshold**: CMS suppresses procedure counts < 11. Awakening providers are "
        "flagged but kept at 0 for rate calculations to avoid inflating screening rates.\n"
        "- **Attribution gap**: Cardiologists *order* PYP scans; nuclear medicine *bills* for them. "
        "Cardiologist-level PYP counts understate true awareness.\n"
        "- **Bone scan specificity**: CPT 78300–78315 filtered to cardiac/IM specialties. Nuclear "
        "medicine and radiology excluded from scoring.\n"
        "- **Medicare only**: ~80% of ATTR-CM patients are Medicare beneficiaries. Commercial payer "
        "volume not captured.\n"
        "- **Data recency**: 2023 CMS data reflects pre-AMVUTTRA CM-approval landscape (March 2025).\n"
        "- **Geography**: Lat/lon derived from provider ZIP code via pgeocode. Providers with "
        "unresolvable ZIPs fall back to state centroid."
    )

    st.markdown("---")

    # ------------------------------------------------------------------ #
    # Section 4: Future Improvements                                      #
    # ------------------------------------------------------------------ #
    st.subheader("Future Improvements")
    st.caption(
        "This prototype uses public CMS data to demonstrate the core analytical logic. "
        "The following enhancements would be incorporated in a production system."
    )

    with st.expander("Early Adopter Propensity Score"):
        st.markdown(
            "**Hypothesis:** Physicians who adopted other novel cardiology diagnostics early — "
            "before they became standard of care — are more likely to be early adopters of PYP "
            "scanning for ATTR-CM. This behavioral pattern is testable using longitudinal CMS "
            "Part B data because several recent innovations received dedicated CPT codes at known "
            "points in time.\n\n"
            "**Implementation** requires pulling Part B PUF files for 2017–2023 (not just 2023) "
            "and extracting year-of-first-billing for three analog innovations:\n\n"
            "| Signal | CPT Codes | Rationale |\n"
            "|--------|-----------|----------|\n"
            "| Strain echocardiography | 93356 (new 2017) | Direct ATTR-CM relevance — 'apical sparing' on strain echo is a recognized red flag; early billers were ahead of the curve on the exact diagnostic technique that feeds into ATTR-CM workup |\n"
            "| Cardiac MRI | 75557–75564 | Same diagnostic mindset — systematic workup of infiltrative heart disease; CMR detects late gadolinium enhancement patterns consistent with amyloid |\n"
            "| TAVR participation | 33361–33366 | Institutional capability signal — ATTR-CM is found in up to 16% of TAVR patients; early TAVR programs should theoretically be screening |\n\n"
            "**Composite score (0–3):**\n"
            "- +1 if strain echo (93356) billing began 2017–2019\n"
            "- +1 if cardiac MRI volume is above specialty median\n"
            "- +1 if TAVR billing predates 2016\n\n"
            "**Highest-priority target profile:** High red-flag volume + zero current PYP scans + "
            "propensity score 2–3 = a physician with the behavioral DNA to adopt rapidly once engaged. "
            "This is analytically elegant but unvalidated — in production it would need to be tested "
            "against a labeled dataset of confirmed ATTR-CM early diagnosers."
        )

    with st.expander("Open Payments (CMS Sunshine Act) Integration"):
        st.markdown(
            "The **CMS Open Payments** database records all pharmaceutical and device company "
            "payments to physicians — speaking fees, consulting arrangements, meals, and research "
            "grants. Adding this as a join layer would enable a relationship-depth dimension "
            "that the current model lacks entirely.\n\n"
            "**What it adds:**\n"
            "- **Alnylam-engaged**: physicians who have received Alnylam payments are already in "
            "the relationship; the question is deepening vs. broadening\n"
            "- **Competitor-engaged**: physicians receiving Pfizer (tafamidis) or BridgeBio "
            "(acoramidis) payments require differentiated competitive messaging\n"
            "- **Unengaged white space**: high-opportunity HCPs with no pharma payments are the "
            "purest new-to-brand opportunity\n"
            "- **KOL identification**: physicians with high total payment volume are likely opinion "
            "leaders whose adoption signals to peers\n\n"
            "**Implementation:** One additional CMS download + NPI join. Could be added to the "
            "pipeline as a fourth data source with minimal structural change."
        )

    with st.expander("Commercial Claims Data (IQVIA, Symphony Health, Komodo Health)"):
        st.markdown(
            "Public CMS data covers Medicare only (~80% of ATTR-CM patients) with a 12–18 month "
            "publication lag. Commercial claims data would materially improve both coverage and "
            "recency.\n\n"
            "| Data Source | What It Adds |\n"
            "|-------------|-------------|\n"
            "| **IQVIA LAAD / Xponent** | Patient-level longitudinal claims across all payers; "
            "true HFpEF diagnosis counts (not just procedure proxies); ATTR-CM Dx rates per HCP; "
            "AMVUTTRA Rx tracking with 1–3 month lag |\n"
            "| **Symphony Health / Integra Connect** | All-payer physician-level claims; "
            "better recency than CMS annual data; enables monitoring of competitive dynamics |\n"
            "| **Komodo Health** | Cited in Alnylam's 2024 investor materials for commercial "
            "market sizing; patient journey mapping from first red-flag symptom through diagnosis "
            "and treatment; particularly powerful for understanding time-to-diagnosis gaps |\n\n"
            "The prototype's funnel schema is **data-source-agnostic by design** — commercial "
            "claims can be substituted as a drop-in replacement at each stage without restructuring "
            "the scoring model."
        )

    with st.expander("Alnylam Internal Data Integration"):
        st.markdown(
            "In a production deployment within Alnylam, four internal data assets would "
            "substantially enhance the model:\n\n"
            "**Alnylam Act® Genetic Testing Program**\n"
            "Free hereditary ATTR genetic testing offered to patients and physicians. The program "
            "captures ordering physician NPIs — any physician ordering Act® testing has already "
            "crossed the threshold of ATTR-CM suspicion. This is Alnylam's most differentiated "
            "proprietary signal and could replace or supplement tafamidis prescribing as the "
            "Established/Active Diagnoser boundary.\n\n"
            "**CRM / Veeva Field Force Data**\n"
            "All logged rep-HCP interactions: call activity, sample requests, speaker program "
            "attendance, and rep notes. Enables identification of white space accounts with no "
            "engagement history, ensures analytics outputs integrate into the workflow reps "
            "actually use, and allows measurement of whether field engagement is changing "
            "screening behavior over time.\n\n"
            "**AWARE Study (Viz.ai Collaboration)**\n"
            "Prospective real-world data from Alnylam's AI collaboration with Viz.ai across 5 "
            "major U.S. integrated health systems. Captures AI-flagged ATTR-CM suspects, "
            "diagnostic follow-through rates, and referral patterns. Will be the richest "
            "leading-indicator dataset Alnylam owns once fully live — prospective and upstream "
            "of any claims data.\n\n"
            "**Specialty Pharmacy Hub Data**\n"
            "Every AMVUTTRA prescription processed through Alnylam's patient services hub, "
            "with time-from-Rx-to-first-infusion, pull-through rates, payer adjudication "
            "outcomes, and discontinuation events. Critical for measuring treatment initiation "
            "barriers at the account level and identifying where field intervention adds the "
            "most value."
        )

    with st.expander("Geographic Demographic Enrichment"):
        st.markdown(
            "The Part B PUF provides no patient-level demographic detail — no age, sex, or race. "
            "Two enrichment approaches would improve the model's ability to identify "
            "high-prevalence geographies:\n\n"
            "**Census demographic data by county**\n"
            "Join provider ZIP codes (from NPPES) to county-level Census data on age distribution, "
            "sex ratio, and racial composition. Two demographic signals are particularly relevant:\n"
            "- **Elderly male population share**: ATTR-CM is predominantly a disease of men over 60; "
            "counties with high elderly male concentration have elevated baseline prevalence\n"
            "- **African American population share**: The V122I TTR variant occurs in ~3–4% of "
            "African Americans and presents as cardiomyopathy. Accounts serving large African "
            "American populations have meaningfully elevated hereditary ATTR-CM prevalence\n\n"
            "**CMS Geographic Beneficiary Summary Files**\n"
            "CMS publishes county-level beneficiary demographic breakdowns joinable to provider "
            "location. These capture the actual Medicare population demographic profile by county, "
            "which is more directly relevant than Census totals for a Medicare-focused model.\n\n"
            "**Note on carpal tunnel surgery:** CPT 64721 (carpal tunnel release) is an extracardiac "
            "ATTR-CM red flag but is billed by hand surgeons and orthopedic surgeons — not "
            "cardiologists. It cannot be attributed to individual cardiologists' patient panels "
            "and is better used as a **geographic weighting factor** (high carpal tunnel surgery "
            "rates in an area suggest elevated hereditary ATTR burden) rather than an HCP-level signal."
        )

    with st.expander("Empirical Model Calibration"):
        st.markdown(
            "The current feature weights (35% echo volume / 45% diagnostic gap / 20% red-flag "
            "breadth) are analytically motivated but not empirically validated. A production "
            "model would calibrate these through the following process:\n\n"
            "**Training data construction**\n"
            "Build a labeled dataset of confirmed ATTR-CM diagnosers (physicians with documented "
            "ATTR-CM patient panels, from internal Act® testing data or Komodo/IQVIA claims) "
            "vs. comparable-specialty non-diagnosers. This ground truth enables supervised "
            "learning rather than expert-specified weights.\n\n"
            "**Model candidates**\n"
            "- Logistic regression: interpretable coefficients; easy to explain to field force\n"
            "- Gradient boosted trees (XGBoost/LightGBM): captures nonlinear interactions "
            "(e.g., echo volume matters differently at high vs. low PYP rates)\n"
            "- The early adopter propensity score would be included as an additional feature\n\n"
            "**Validation**\n"
            "Known academic ATTR amyloidosis centers — Mayo Clinic (MN), Cleveland Clinic (OH), "
            "Columbia (NY), UCSF (CA), Brigham and Women's (MA) — should rank in the top decile. "
            "If they don't, the model has a calibration problem.\n\n"
            "**Important caveat:** This prototype is built on 2023 data predating AMVUTTRA's "
            "ATTR-CM approval (March 2025). A production model trained on 2025–2026 data would "
            "reflect post-launch awareness levels, which are substantially higher."
        )

    st.markdown("---")
    with st.expander("Preview raw processed_hcps.csv (first 50 rows)"):
        st.dataframe(df.head(50))


# ---------------------------------------------------------------------------

def main():
    # Header
    st.markdown(
        """
        <div style="background:#1a3a5c;padding:18px 24px;border-radius:10px;margin-bottom:16px;">
          <div style="color:rgba(255,255,255,0.6);font-size:11px;letter-spacing:2px;text-transform:uppercase;">
            Customer & Account Growth
          </div>
          <div style="color:white;font-size:22px;font-weight:700;margin-top:4px;">
            ATTR-CM HCP Opportunity Scoring Model
          </div>
          <div style="color:rgba(255,255,255,0.7);font-size:13px;margin-top:4px;">
            Identifying undiagnosed ATTR-CM patients via CMS Medicare Part B & Part D data · 2023 vintage
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # Data vintage warning banner
    st.warning(f"**Data Note:** {DATA_VINTAGE_NOTE}", icon="⚠️")

    # Load data
    df = load_data()

    # Sidebar + filters
    filtered = render_sidebar(df)

    # KPI strip
    render_kpis(filtered, df)

    st.markdown("---")

    # Main tabs
    tab_map, tab_table, tab_funnel, tab_methodology = st.tabs([
        "🗺️ Map", "📋 HCP Table", "🔽 Funnel", "ℹ️ Methodology"
    ])

    with tab_map:
        if len(filtered) == 0:
            st.info("No HCPs match the current filters.")
        else:
            render_map_tab(filtered)

    with tab_table:
        if len(filtered) == 0:
            st.info("No HCPs match the current filters.")
        else:
            render_table_tab(filtered)

    with tab_funnel:
        if len(filtered) == 0:
            st.info("No HCPs match the current filters.")
        else:
            render_funnel_tab(filtered)

    with tab_methodology:
        render_methodology_tab(df)


if __name__ == "__main__":
    main()
