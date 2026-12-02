#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Streamlit dashboard for exploring CO2 emissions (2000–2022)."""

from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st


st.set_page_config(
    page_title="CO2 Emissions Dashboard",
    page_icon="🌱",
    layout="wide",
)


@st.cache_data
def load_data():
    """Load and validate the CO2 dataset."""
    app_dir = Path(__file__).resolve().parent
    possible_paths = [
        app_dir.parent / "data" / "co2_emissions.csv",
        app_dir / "data" / "co2_emissions.csv",
        Path.cwd() / "data" / "co2_emissions.csv",
    ]
    data_path = next((p for p in possible_paths if p.exists()), None)

    if data_path is None:
        raise FileNotFoundError(
            "Could not find co2_emissions.csv. Put it in a folder named "
            "'data' at the repository root (or in the app folder)."
        )

    data = pd.read_csv(data_path)
    required_columns = {
        "Year", "Country", "Region", "CO2_Mt", "CO2_per_capita"
    }
    missing = required_columns.difference(data.columns)
    if missing:
        raise ValueError(
            "The dataset is missing these required columns: "
            + ", ".join(sorted(missing))
        )

    data["Year"] = pd.to_numeric(data["Year"], errors="coerce")
    data["CO2_Mt"] = pd.to_numeric(data["CO2_Mt"], errors="coerce")
    data["CO2_per_capita"] = pd.to_numeric(
        data["CO2_per_capita"], errors="coerce"
    )
    data = data.dropna(
        subset=["Year", "Country", "Region", "CO2_Mt", "CO2_per_capita"]
    ).copy()
    data["Year"] = data["Year"].astype(int)
    data["Date"] = pd.to_datetime(data["Year"].astype(str) + "-01-01")

    if data.empty:
        raise ValueError("The dataset contains no usable rows.")

    return data


try:
    df = load_data()
except (FileNotFoundError, ValueError, pd.errors.ParserError) as error:
    st.error(str(error))
    st.info(
        "Check that data/co2_emissions.csv is included in your project "
        "and that it contains Year, Country, Region, CO2_Mt and "
        "CO2_per_capita columns."
    )
    st.stop()


st.title("🌱 CO₂ Emissions Explorer")
st.caption(
    "Explore total CO₂ emissions and emissions per capita by country and year. "
    "Source: Our World in Data — "
    "[CO₂ emissions](https://ourworldindata.org/co2-emissions)."
)

# Sidebar filters
with st.sidebar:
    st.header("Filters")

    regions = ["All regions"] + sorted(df["Region"].dropna().unique().tolist())
    selected_region = st.selectbox("Region", regions)

    if selected_region == "All regions":
        country_options = sorted(df["Country"].dropna().unique().tolist())
    else:
        country_options = sorted(
            df.loc[df["Region"] == selected_region, "Country"]
            .dropna()
            .unique()
            .tolist()
        )

    selected_countries = st.multiselect(
        "Countries",
        options=country_options,
        default=country_options[:3],
    )

    min_year = int(df["Year"].min())
    max_year = int(df["Year"].max())
    default_start = max(min_year, 2000)
    default_end = min(max_year, 2022)
    if default_start > default_end:
        default_start, default_end = min_year, max_year

    year_range = st.slider(
        "Year range",
        min_value=min_year,
        max_value=max_year,
        value=(default_start, default_end),
    )

    st.divider()
    metric = st.radio(
        "Metric",
        ["Total CO2 (Mt)", "CO2 per capita"],
    )

if not selected_countries:
    st.warning("Select at least one country to display the dashboard.")
    st.stop()

# Apply filters
filtered = df[
    df["Country"].isin(selected_countries)
    & df["Year"].between(year_range[0], year_range[1])
].copy()

if filtered.empty:
    st.warning("No data matches these filters. Try another country or year range.")
    st.stop()

y_col = "CO2_Mt" if metric == "Total CO2 (Mt)" else "CO2_per_capita"
y_label = "CO₂ emissions (million tonnes)" if y_col == "CO2_Mt" else "CO₂ per capita"

st.caption(
    f"Showing {filtered['Country'].nunique()} countries · "
    f"{len(filtered):,} records · {selected_region} · "
    f"{year_range[0]}–{year_range[1]} · {metric}"
)

# KPI calculations use total CO2 emissions, independent of the chart metric.
first_year = int(filtered["Year"].min())
last_year = int(filtered["Year"].max())

first_year_total = filtered.loc[
    filtered["Year"] == first_year, "CO2_Mt"
].sum()
last_year_total = filtered.loc[
    filtered["Year"] == last_year, "CO2_Mt"
].sum()

if first_year_total != 0:
    percentage_change = (
        (last_year_total - first_year_total) / abs(first_year_total)
    ) * 100
    percentage_text = f"{percentage_change:+.1f}%"
else:
    percentage_text = "N/A"

latest_country_totals = (
    filtered.loc[filtered["Year"] == last_year]
    .groupby("Country", as_index=False)["CO2_Mt"]
    .sum()
    .sort_values("CO2_Mt", ascending=False)
)

if not latest_country_totals.empty:
    highest_country = latest_country_totals.iloc[0]["Country"]
    highest_country_value = latest_country_totals.iloc[0]["CO2_Mt"]
    highest_country_text = f"{highest_country} ({highest_country_value:,.1f} Mt)"
else:
    highest_country_text = "N/A"

# KPI row requested in the Lecture 10 class exercise.
kpi1, kpi2, kpi3 = st.columns(3)
kpi1.metric(
    f"Total CO₂ in {last_year}",
    f"{last_year_total:,.1f} Mt",
)
kpi2.metric(
    f"Change in total CO₂ ({first_year}–{last_year})",
    percentage_text,
    help="Percentage change in combined CO₂ emissions across the selected countries.",
)
kpi3.metric(
    f"Highest-emitting country in {last_year}",
    highest_country_text,
)

st.divider()

# Charts
left_col, right_col = st.columns(2)

with left_col:
    line_fig = px.line(
        filtered,
        x="Year",
        y=y_col,
        color="Country",
        labels={"Year": "", y_col: y_label},
        title=f"{metric} over time",
        template="plotly_white",
        hover_name="Country",
        hover_data={"Country": False},
        color_discrete_sequence=px.colors.qualitative.Safe,
    )
    line_fig.update_layout(
        font=dict(family="Arial"),
        legend_title_text="Country",
    )
    st.plotly_chart(line_fig, use_container_width=True)

with right_col:
    latest_chart_data = (
        filtered.loc[filtered["Year"] == last_year]
        .groupby("Country", as_index=False)[y_col]
        .sum()
        .sort_values(y_col, ascending=True)
    )
    bar_fig = px.bar(
        latest_chart_data,
        x=y_col,
        y="Country",
        orientation="h",
        labels={y_col: y_label, "Country": ""},
        title=f"{metric} ranking in {last_year}",
        template="plotly_white",
        color_discrete_sequence=["#2E75B6"],
    )
    bar_fig.update_layout(
        font=dict(family="Arial"),
        xaxis=dict(range=[0, latest_chart_data[y_col].max() * 1.15]),
    )
    bar_fig.update_traces(marker_line_width=0)
    st.plotly_chart(bar_fig, use_container_width=True)

with st.expander("About the KPIs"):
    st.write(
        f"- **Total CO₂:** Sum of `CO2_Mt` for all selected countries in {last_year}.\n"
        f"- **Percentage change:** Change in combined `CO2_Mt` from {first_year} "
        f"to {last_year}.\n"
        f"- **Highest-emitting country:** Country with the largest combined "
        f"`CO2_Mt` in {last_year}."
    )
