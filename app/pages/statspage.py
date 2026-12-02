import streamlit as st
import pandas as pd
import plotly.express as px
import numpy as np
import plotly.graph_objects as go
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PROCESSED = ROOT / "data" / "processed"

@st.cache_data
def load_stats_data():
    data = pd.read_csv(PROCESSED / "team_games_manager.csv")
    counterfactuals = pd.read_csv(PROCESSED / "round_counterfactuals.csv")
    results_pvxp = pd.read_csv(PROCESSED / "sdid_results_pvexp.csv")
    results_pt = pd.read_csv(PROCESSED / "sdid_results_points.csv")
    results_gd = pd.read_csv(PROCESSED / "sdid_results_goal_diff.csv")
    return data, counterfactuals, results_pvxp, results_pt, results_gd

data, counterfactuals, results_pvxp, results_pt, results_gd = load_stats_data()

leagues = data["league"].unique().tolist()
seasons = data["season"].unique().tolist()
sdid_variables = ["Points", "Points Versus Expected Points", "Goal Difference"]

st.title("SDID Results")

sdid_variable = st.selectbox("Variable", sdid_variables)

if sdid_variable == "Points Versus Expected Points":
    sdid_data = results_pvxp.copy()
    actual_col, sdid_col = "points_vs_exp", "sdid_points_vs_exp"
elif sdid_variable == "Goal Difference":
    sdid_data = results_gd.copy()
    actual_col, sdid_col = "goal_diff", "sdid_goal_diff"
else:
    sdid_data = results_pt.copy()
    actual_col, sdid_col = "points", "sdid_points"

LEAGUE_NAMES = {
    "BL": "Bundesliga",
    "L1": "Ligue 1",
    "SA": "Serie A",
    "PL": "Premier League",
    "LL": "La Liga",
}

SEASON_NAMES = {
    "2122": "21/22",
    "2223": "22/23",
    "2324": "23/24",
    "2425": "24/25",
    "2526": "25/26",
}



r1, r2 = st.columns(2)

with r1:
    st.subheader("Treatment Effect")
    sdid_data["Significance"] = np.where(
        sdid_data["p_value"] < 0.05, "p < 0.05", "Not significant"
    )

    att_chart = px.scatter(
        sdid_data,
        x="sacking_round",
        y="att",
        color="Significance",
        color_discrete_map={"p < 0.05": "red", "Not significant": "blue"},
        hover_data={
            "team": True,
            "season": True,
            "p_value": ":.3f",
            "Significance": False,
        },
        opacity=0.85
    )

    att_chart.add_hline(y=0,
        line_color="gray",
        line_dash="dash",
        line_width=1.5
    )
    
    att_chart.update_layout(
        xaxis_title="First Matchday with new Coach",
        yaxis_title="Treatment Effect",
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="right",
            x=1,
            title_text=""
        ),
        margin=dict(l=20, r=20, t=40, b=20)
    )
    st.plotly_chart(att_chart, use_container_width=True)

with r2:
    st.subheader("Significance")
    pv_chart = px.histogram(sdid_data, x="p_value")
    pv_chart.update_traces(xbins=dict(size=0.025))
    pv_chart.update_layout(xaxis_title="P-Value", yaxis_title="Frequency", bargap=0.2)
    st.plotly_chart(pv_chart, use_container_width=True)   

r3, r4 = st.columns(2)

with r3:
    st.subheader("Pre-Post-Correlation")

    cf_merged = counterfactuals.merge(
        sdid_data[["unit_id", "sacking_round"]], on="unit_id"
    )
    cf_merged["event_time"] = cf_merged["round"] - cf_merged["sacking_round"]

    pre_df = (
        cf_merged[cf_merged["event_time"] < 0]
        .groupby(["unit_id", "team", "season"])[actual_col]
        .mean()
        .rename("pre_actual")
    )
    post_act_df = (
        cf_merged[cf_merged["event_time"] >= 0]
        .groupby(["unit_id", "team", "season"])[actual_col]
        .mean()
        .rename("post_actual")
    )

    corr_df = (
        pd.concat([pre_df, post_act_df], axis=1)
        .reset_index()
        .merge(sdid_data[["unit_id", "att"]], on="unit_id")
    )
    corr_df["post_counterfactual"] = corr_df["post_actual"] - corr_df["att"]

    r_cf = corr_df["pre_actual"].corr(corr_df["post_counterfactual"])
    r_act = corr_df["pre_actual"].corr(corr_df["post_actual"])

    corr_chart = go.Figure()

    # Post-treatment Counterfactual
    corr_chart.add_trace(
        go.Scatter(
            x=corr_df["pre_actual"],
            y=corr_df["post_counterfactual"],
            mode="markers",
            name=f"Post Counterfactual (r = {r_cf:.2f})",
            marker=dict(color="red", size=6, opacity=0.85),
            text=corr_df["team"] + " (" + corr_df["season"].astype(str) + ")",
            hovertemplate="%{text}<br>Pre Actual: %{x:.2f}<br>Post Counterfactual: %{y:.2f}<extra></extra>",
        )
    )

    # Post-treatment Actual
    corr_chart.add_trace(
        go.Scatter(
            x=corr_df["pre_actual"],
            y=corr_df["post_actual"],
            mode="markers",
            name=f"Post Actual (r = {r_act:.2f})",
            marker=dict(color="blue", size=6, opacity=0.55),
            text=corr_df["team"] + " (" + corr_df["season"].astype(str) + ")",
            hovertemplate="%{text}<br>Pre Actual: %{x:.2f}<br>Post Actual: %{y:.2f}<extra></extra>",
        )
    )

    # 45-degree line
    all_vals = pd.concat(
        [corr_df["pre_actual"], corr_df["post_counterfactual"], corr_df["post_actual"]]
    )
    min_val, max_val = all_vals.min(), all_vals.max()

    corr_chart.add_trace(
        go.Scatter(
            x=[min_val, max_val],
            y=[min_val, max_val],
            mode="lines",
            name="45° Line",
            line=dict(color="gray", dash="dash", width=1.5),
            hoverinfo="skip",
        )
    )

    corr_chart.update_layout(
        xaxis_title=f"Pre-Sacking Average ({sdid_variable})",
        yaxis_title=f"Post-Sacking Average ({sdid_variable})",
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="right",
            x=1,
            title_text="",
        ),
        margin=dict(l=20, r=20, t=40, b=20),
    )

    st.plotly_chart(corr_chart, use_container_width=True)

with r4:
    st.subheader("Average Trajectory around Sacking")

    window = cf_merged[(cf_merged["event_time"] >= -15) & (cf_merged["event_time"] <= 15)]

    event_df = (
        window.groupby("event_time")[[actual_col, sdid_col]]
        .mean()
        .reset_index()
    )

    event_chart = go.Figure()

    # Actual average trajectory
    event_chart.add_trace(
        go.Scatter(
            x=event_df["event_time"],
            y=event_df[actual_col],
            mode="lines+markers",
            name="Actual Average",
            line=dict(color="blue", width=2),
            marker=dict(size=5),
        )
    )

    # counterfactual average trajectory
    event_chart.add_trace(
        go.Scatter(
            x=event_df["event_time"],
            y=event_df[sdid_col],
            mode="lines+markers",
            name="SDID Counterfactual",
            line=dict(color="red", dash="dash", width=2),
            marker=dict(size=5),
        )
    )

    # line at event_time = 0
    event_chart.add_vline(
        x=0,
        line_width=1.5,
        line_dash="dot",
        line_color="green",
        annotation_text="New Coach",
        annotation_position="top right",
    )

    event_chart.update_layout(
        xaxis_title="Matchdays Relative to Sacking",
        yaxis_title=f"Average {sdid_variable}",
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="right",
            x=1,
            title_text="",
        ),
        margin=dict(l=20, r=20, t=40, b=20),
    )

    st.plotly_chart(event_chart, use_container_width=True)

st.divider()

st.header("Club Explorer")

s1, s2, s3 = st.columns(3)

with s1:
    league = st.selectbox(
            "League",
            data["league"].unique().tolist(),
            format_func=lambda code: LEAGUE_NAMES.get(code, code),
        )

league_data = data[data["league"] == league]

with s2:
    season = st.selectbox(
            "Season",
            sorted(league_data["season"].unique().tolist()),
            format_func=lambda code: SEASON_NAMES.get(str(code), str(code)),
        )


season_data = league_data[league_data["season"] == season]

clubs = season_data["team"].unique().tolist()

with s3:
    club = st.selectbox("Club", clubs)

club_data = season_data[season_data["team"] == club].copy()
club_data["cum_pvexp"] = club_data["points_vs_exp"].cumsum()

season_counterfactuals = counterfactuals[counterfactuals["season"] == season].copy()
club_counterfactuals = season_counterfactuals[season_counterfactuals["team"] == club].copy()

treated_rounds = club_data.loc[club_data["treated"] == 1, "round"]
if not treated_rounds.empty:
    treatment_round = treated_rounds.min()
else: 
    treatment_round = 0

number_of_teams = len(clubs)

g1, g2 = st.columns(2)

with g1:
    st.subheader("League Position")
    position_chart = px.line(club_data, x="round", y="position", markers=True)
    position_chart.update_yaxes(range=[number_of_teams + 0.5, 0.5])
    if treatment_round:
        position_chart.add_vline(
                x=treatment_round,
                line_width=2,
                line_dash="dot",
                line_color="green",
                annotation_text="New head coach",
                annotation_position="top right"
            )
    position_chart.update_layout(xaxis_title="Matchday", yaxis_title="Position")
    st.plotly_chart(position_chart)

with g2:
    st.subheader("Cumulative Points vs. Exp.")
    luck_chart = px.line(club_data, x="round", y="cum_pvexp", markers=True)
    luck_chart.add_hline(y=0,
                    line_color="gray",
                    line_dash="dash",
                    line_width=1.5)
    if treatment_round:
        luck_chart.add_vline(
                x=treatment_round,
                line_width=2,
                line_dash="dot",
                line_color="green",
                annotation_text="New head coach",
                annotation_position="top right"
            )
    luck_chart.update_layout(xaxis_title="Matchday", yaxis_title="Points above or below expected")
    st.plotly_chart(luck_chart)

st.subheader("Performance Versus Counterfactual")

counterfactual_chart = px.line(club_data, x="round", y="cum_points", markers=True)
counterfactual_chart.update_traces(name = "Actual points", line=dict(color="blue", dash="dash"), marker=dict(color="blue"), showlegend=True)

if treatment_round:
    counterfactual_chart2 = px.line(club_counterfactuals, x="round", y="sdid_cum_points", markers=True)
    counterfactual_chart2.update_traces(name = "counterfactual", line=dict(color="red", dash="dash"), marker=dict(color="red"), showlegend=True)
    counterfactual_chart.add_vline(
        x=treatment_round,
        line_width=2,
        line_dash="dot",
        line_color="green",
        annotation_text="New head coach",
        annotation_position="top right"
    )

    counterfactual_chart.add_traces(counterfactual_chart2.data)

counterfactual_chart.update_layout(xaxis_title="Matchday", yaxis_title="Points")
st.plotly_chart(counterfactual_chart)