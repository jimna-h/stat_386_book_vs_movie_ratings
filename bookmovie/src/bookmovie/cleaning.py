"""Clean the collected coverage data and select the analysis cohort."""

import argparse
from datetime import date
from pathlib import Path

import pandas as pd

DEFAULT_INPUT = Path("data/coverage_sample.csv")
DEFAULT_OUTPUT = Path("data/coverage_clean.csv")

REQUIRED_COLUMNS = {
    "date_OL",
    "date_HC",
    "rating_OL",
    "votes_OL",
    "pages_OL",
    "rating_HC",
    "votes_HC",
    "pages_HC",
    "rating_tmdb",
    "votes_tmdb",
    "budget_tmdb",
    "revenue_tmdb",
    "runtime_tmdb",
    "mpaa_tmdb",
    "form",
    "title_OL",
    "title_HC",
    "author_OL",
    "author_HC",
}


def _numeric(frame: pd.DataFrame, column: str) -> pd.Series:
    return pd.to_numeric(frame[column], errors="coerce")


def _combine_text(open_library: pd.Series, hardcover: pd.Series) -> pd.Series:
    ol = open_library.astype("string").str.strip().replace("", pd.NA)
    hc = hardcover.astype("string").str.strip().replace("", pd.NA)
    return hc.combine_first(ol)


def clean_frame(raw: pd.DataFrame) -> pd.DataFrame:
    """Apply the package cleaning and cohort rules to a coverage DataFrame."""
    missing = REQUIRED_COLUMNS - set(raw.columns)
    if missing:
        raise ValueError(f"Input data is missing required columns: {sorted(missing)}")

    raw = raw.copy()
    text_columns = {
        "date_HC",
        "mpaa_tmdb",
        "form",
        "title_OL",
        "title_HC",
        "author_OL",
        "author_HC",
    }
    for column in REQUIRED_COLUMNS - text_columns:
        raw[column] = _numeric(raw, column)

    # Open Library dates are years. Hardcover dates may be full dates or years.
    raw["date_OL"] = _numeric(raw, "date_OL")
    hc_text = raw["date_HC"].astype("string").str.strip()
    hc_year = pd.to_datetime(hc_text, errors="coerce", format="mixed").dt.year
    raw["date_HC"] = hc_year.fillna(pd.to_numeric(hc_text, errors="coerce"))

    clean = raw.copy()
    clean["row_id"] = range(1, len(raw) + 1)

    for source in ("OL", "HC"):
        rating = f"rating_{source}"
        votes = f"votes_{source}"
        rating_values = raw[rating].mask(raw[votes].isna() | raw[votes].le(0))
        clean[rating] = rating_values / 5
        clean[f"date_{source}"] = raw[f"date_{source}"].mask(
            raw[f"date_{source}"].le(0)
        )
        clean[f"pages_{source}"] = raw[f"pages_{source}"].mask(
            raw[f"pages_{source}"].eq(0)
        )

    # Exclude future Hardcover dates relative to the run year; reruns can
    # therefore change records with publication dates near the current year.
    current_year = date.today().year
    invalid_hc_year = clean["date_HC"].notna() & (
        clean["date_HC"].lt(1400) | clean["date_HC"].gt(current_year)
    )
    clean["date_HC"] = clean["date_HC"].mask(invalid_hc_year)

    clean["rating_tmdb"] = raw["rating_tmdb"].mask(
        raw["votes_tmdb"].le(0)
    ) / 10
    clean["budget_tmdb"] = raw["budget_tmdb"].mask(raw["budget_tmdb"].lt(1000))
    clean["revenue_tmdb"] = raw["revenue_tmdb"].mask(raw["revenue_tmdb"].lt(1000))
    clean["runtime_tmdb"] = raw["runtime_tmdb"].mask(raw["runtime_tmdb"].eq(0))

    clean["mpaa_tmdb"] = raw["mpaa_tmdb"].astype("string").str.strip()
    clean.loc[clean["mpaa_tmdb"].eq(""), "mpaa_tmdb"] = pd.NA

    form = raw["form"].astype("string").str.strip().str.lower()
    clean["form_group"] = "other"
    for pattern, group in (
        ("novel", "novel"),
        ("play|drama", "play"),
        ("narration", "narration"),
        ("novella", "novella"),
        ("short story", "short story"),
    ):
        clean.loc[form.str.contains(pattern, regex=True, na=False), "form_group"] = group

    clean["title_book_combined"] = _combine_text(raw["title_OL"], raw["title_HC"])
    clean["author_book_combined"] = _combine_text(raw["author_OL"], raw["author_HC"])
    clean["year_book_combined"] = pd.concat(
        [clean["date_OL"], clean["date_HC"]], axis=1
    ).min(axis=1, skipna=True)
    clean["rating_book_combined"] = pd.concat(
        [clean["rating_OL"], clean["rating_HC"]], axis=1
    ).mean(axis=1, skipna=True)
    clean["rating_book_combined_weighted"] = _weighted_rating(
        clean["rating_OL"], clean["rating_HC"], raw["votes_OL"], raw["votes_HC"]
    )
    clean["votes_book_combined"] = raw["votes_OL"].fillna(0) + raw[
        "votes_HC"
    ].fillna(0)
    no_book_votes = raw["votes_OL"].isna() & raw["votes_HC"].isna()
    clean.loc[no_book_votes, "votes_book_combined"] = pd.NA
    clean["pages_book_combined"] = pd.concat(
        [clean["pages_OL"], clean["pages_HC"]], axis=1
    ).mean(axis=1, skipna=True)

    has_title = (
        raw["title_OL"].astype("string").str.strip().ne("").fillna(False)
        | raw["title_HC"].astype("string").str.strip().ne("").fillna(False)
    )
    eligible = (
        clean["rating_tmdb"].notna()
        & raw["votes_tmdb"].ge(20)
        & clean["runtime_tmdb"].ge(40)
        & has_title
    )
    return clean.loc[eligible].copy()


def _weighted_rating(
    rating_ol: pd.Series,
    rating_hc: pd.Series,
    votes_ol: pd.Series,
    votes_hc: pd.Series,
) -> pd.Series:
    valid_ol = rating_ol.notna() & votes_ol.notna() & votes_ol.gt(0)
    valid_hc = rating_hc.notna() & votes_hc.notna() & votes_hc.gt(0)
    weight_ol = votes_ol.where(valid_ol, 0)
    weight_hc = votes_hc.where(valid_hc, 0)
    total_votes = weight_ol + weight_hc
    weighted_sum = rating_ol.where(valid_ol, 0) * weight_ol + rating_hc.where(
        valid_hc, 0
    ) * weight_hc
    return weighted_sum.div(total_votes.where(total_votes.gt(0)))


def clean_data(input_csv: Path = DEFAULT_INPUT, output_csv: Path = DEFAULT_OUTPUT) -> int:
    """Read, clean, filter, and write the analysis cohort; return its row count."""
    raw = pd.read_csv(input_csv, keep_default_na=True)
    analysis = clean_frame(raw)
    output_csv.parent.mkdir(parents=True, exist_ok=True)
    analysis.to_csv(output_csv, index=False, na_rep="")
    print(f"Rows: {len(analysis)}  Columns: {len(analysis.columns)}")
    print(f"Saved cleaned analysis data to {output_csv}")
    return len(analysis)


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(
        description="Clean coverage data and select the feature-film analysis cohort."
    )
    parser.add_argument("--input-csv", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--output-csv", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args(argv)
    clean_data(args.input_csv, args.output_csv)


if __name__ == "__main__":
    main()
