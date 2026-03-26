# -----------------------------
# FIXED CONFIG (GENIE v19)
# -----------------------------
BASE_URL = "https://www.cbioportal.org/api"
STUDY_ID = "genie_public"  # locked to GENIE Cohort v19.0-public

HEADERS = {
    "Accept": "application/json"
}

# -----------------------------
# API CALL (GENIE ONLY)
# -----------------------------
@st.cache_data(show_spinner=False)
def fetch_mutations(gene):
    url = f"{BASE_URL}/mutations/fetch"

    payload = {
        "geneSymbols": [gene],
        "studyIds": [STUDY_ID]
    }

    response = requests.post(url, json=payload, headers=HEADERS)
    response.raise_for_status()
    return response.json()


# -----------------------------
# FREQUENCY (GENIE-STYLE)
# -----------------------------
def compute_frequency(data, mutation):
    if not data:
        return 0, 0, 0

    df = pd.DataFrame(data)

    # Clean data
    df = df[df["proteinChange"].notna()].copy()

    # Total unique sequenced samples
    total_cases = df["sampleId"].nunique()

    # Exact mutation match
    match_df = df[df["proteinChange"].str.upper() == mutation.upper()]

    mutation_cases = match_df["sampleId"].nunique()

    frequency = mutation_cases / total_cases if total_cases else 0

    return mutation_cases, total_cases, frequency


# -----------------------------
# POSITION PARSER
# -----------------------------
def extract_position(protein_change):
    match = re.search(r"(\d+)", str(protein_change))
    return int(match.group(1)) if match else None


# -----------------------------
# LOLLIPOP PLOT (GENIE-LIKE)
# -----------------------------
def build_lollipop_plot(data, gene, highlight_mutation=None):
    df = pd.DataFrame(data)

    df = df[df["proteinChange"].notna()].copy()

    df["position"] = df["proteinChange"].apply(extract_position)
    df = df[df["position"].notna()]

    # Count frequency per position
    freq = df.groupby("position").size().reset_index(name="count")

    # Extract highlight position
    highlight_pos = extract_position(highlight_mutation)

    fig = go.Figure()

    # stems
    for _, row in freq.iterrows():
        fig.add_trace(go.Scatter(
            x=[row["position"], row["position"]],
            y=[0, row["count"]],
            mode='lines',
            showlegend=False
        ))

    # heads
    fig.add_trace(go.Scatter(
        x=freq["position"],
        y=freq["count"],
        mode='markers',
        marker=dict(
            size=10,
            color=[
                "red" if highlight_pos == pos else "blue"
                for pos in freq["position"]
            ]
        ),
        text=[
            f"Position {p}<br>Count {c}"
            for p, c in zip(freq["position"], freq["count"])
        ],
        hoverinfo="text"
    ))

    fig.update_layout(
        title=f"{gene} Mutations (GENIE Cohort v19.0)",
        xaxis_title="Protein Position",
        yaxis_title="Mutation Count",
        height=500
    )

    return fig


# -----------------------------
# STREAMLIT UI
# -----------------------------
st.title("🧬 GENIE Mutation Explorer")

st.markdown("**Study fixed to:** GENIE Cohort v19.0-public")

gene = st.text_input("Gene", value="CCND3")
mutation = st.text_input("Mutation (e.g. I290K)", value="I290K")

if st.button("Search"):

    with st.spinner("Querying GENIE..."):
        try:
            data = fetch_mutations(gene)

            if not data:
                st.warning("No data found for this gene.")
                st.stop()

            # Frequency
            mutation_cases, total_cases, frequency = compute_frequency(data, mutation)

            # -----------------------------
            # RESULTS
            # -----------------------------
            st.subheader("📊 Mutation Frequency")

            st.write(f"**Gene:** {gene}")
            st.write(f"**Mutation:** {mutation}")
            st.write(f"**Cases with mutation:** {mutation_cases}")
            st.write(f"**Total cases (GENIE):** {total_cases}")
            st.write(f"**Frequency:** {frequency:.4f} ({frequency*100:.2f}%)")

            # -----------------------------
            # LOLLIPOP
            # -----------------------------
            st.subheader("📈 Lollipop Plot")

            fig = build_lollipop_plot(data, gene, mutation)
            st.plotly_chart(fig, use_container_width=True)

        except Exception as e:
            st.error(f"Error: {e}")
