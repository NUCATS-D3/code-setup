# /// script
# requires-python = ">=3.12"
# dependencies = [
#     "altair==6.4.0",
#     "marimo==0.26.1",
#     "numpy==2.5.5",
#     "polars==2.2.0",
# ]
# ///

import marimo

__generated_with = "0.26.1"
app = marimo.App(width="medium")


@app.cell
def _():
    import marimo as mo
    import numpy as np
    import polars as pl

    return mo, np, pl


@app.cell
def _(mo):
    mo.md("""
    # Clinic visits (synthetic)

    Monthly visit counts, median wait times, and no-show rates for four made-up
    clinics in 2026. The numbers are generated below with a fixed seed; none of
    them are real.

    **Demo prompt for the agent (with `marimo-pair`):** *"Add a line chart of
    monthly visits per clinic, coloured by clinic, below the summary table."*
    """)


@app.cell
def _(np, pl):
    rng = np.random.default_rng(2026)
    clinics = ["Cardiology", "Endocrinology", "Primary Care", "Pulmonology"]
    base_visits = {"Cardiology": 420, "Endocrinology": 260, "Primary Care": 910, "Pulmonology": 310}
    months = pl.date_range(pl.date(2026, 1, 1), pl.date(2026, 12, 1), "1mo", eager=True)

    rows = [
        {
            "clinic": clinic,
            "month": month,
            # Winter peak (Jan and Dec) plus noise.
            "visits": int(base_visits[clinic] * (1 + 0.15 * np.cos(2 * np.pi * i / 12)) + rng.normal(0, 25)),
            "median_wait_min": round(float(rng.gamma(9, 2.2)), 1),
            "no_show_rate": round(float(rng.beta(2, 18)), 3),
        }
        for clinic in clinics
        for i, month in enumerate(months)
    ]
    visits = pl.DataFrame(rows)
    return clinics, visits


@app.cell
def _(clinics, mo):
    clinic_picker = mo.ui.multiselect(options=clinics, value=clinics, label="Clinics")
    clinic_picker
    return (clinic_picker,)


@app.cell
def _(clinic_picker, pl, visits):
    selected = visits.filter(pl.col("clinic").is_in(clinic_picker.value))
    selected
    return (selected,)


@app.cell
def _(pl, selected):
    summary = (
        selected.group_by("clinic")
        .agg(
            pl.col("visits").sum().alias("total_visits"),
            pl.col("median_wait_min").mean().round(1).alias("mean_wait_min"),
            pl.col("no_show_rate").mean().round(3).alias("mean_no_show_rate"),
        )
        .sort("total_visits", descending=True)
    )
    summary


if __name__ == "__main__":
    app.run()
