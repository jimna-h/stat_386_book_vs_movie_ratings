"""Interactive exploration, prediction, and nearest-example app."""

from pathlib import Path

import numpy as np
import pandas as pd
import streamlit as st
from scipy.stats import f_oneway
from sklearn.compose import ColumnTransformer
from sklearn.dummy import DummyRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, r2_score
from sklearn.model_selection import GroupKFold, cross_val_predict
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

from bookmovie import analyze_rating_relationship


RATING_SOURCES = {
    "Vote-weighted combined": ("rating_book_combined_weighted", "votes_book_combined"),
    "Simple combined": ("rating_book_combined", "votes_book_combined"),
    "Open Library": ("rating_OL", "votes_OL"),
    "Hardcover": ("rating_HC", "votes_HC"),
}
MIN_FILM_VOTES = 20

st.set_page_config(page_title="Do good books make good movies?", layout="wide")


@st.cache_data
def load_data() -> pd.DataFrame:
    """Load the prepared project dataset relative to this app file."""
    path = Path(__file__).resolve().parents[1] / "data" / "coverage_clean.csv"
    return pd.read_csv(path)


def book_clusters(frame: pd.DataFrame) -> pd.Series:
    """Create a book-level cluster key from the combined title and author."""
    title = frame["title_book_combined"].astype("string").str.strip().str.casefold()
    author = frame["author_book_combined"].astype("string").str.strip().str.casefold()
    key = title.fillna("<missing>") + "\x1f" + author.fillna("<missing>")
    missing_title = title.isna()
    key.loc[missing_title] = [f"<row-{index}>" for index in frame.index[missing_title]]
    return key


@st.cache_data(show_spinner="Calculating clustered confidence intervals…")
def cached_association(
    frame: pd.DataFrame,
    rating_column: str,
    votes_column: str,
    minimum_votes: int,
    bootstrap_replicates: int,
):
    """Cache repeated correlation calculations for Streamlit reruns."""
    return analyze_rating_relationship(
        frame,
        book_rating_column=rating_column,
        book_votes_column=votes_column,
        minimum_book_votes=minimum_votes,
        minimum_film_votes=MIN_FILM_VOTES,
        bootstrap_replicates=bootstrap_replicates,
        random_state=386,
    )


def _sync_scalar_from_slider(key: str) -> None:
    st.session_state[f"{key}_number"] = st.session_state[f"{key}_slider"]


def _sync_slider_from_scalar(key: str) -> None:
    st.session_state[f"{key}_slider"] = st.session_state[f"{key}_number"]


def synced_scalar_filter(
    label: str, minimum: int, maximum: int, default: int, key: str, step: int = 1
) -> int:
    """Render a scalar slider and number box that stay in sync."""
    slider_key = f"{key}_slider"
    number_key = f"{key}_number"
    default = min(maximum, max(minimum, default))
    st.session_state.setdefault(slider_key, default)
    st.session_state.setdefault(number_key, default)
    st.session_state[slider_key] = min(maximum, max(minimum, st.session_state[slider_key]))
    st.session_state[number_key] = min(maximum, max(minimum, st.session_state[number_key]))

    st.slider(
        label,
        min_value=minimum,
        max_value=maximum,
        step=step,
        key=slider_key,
        on_change=_sync_scalar_from_slider,
        args=(key,),
    )
    st.number_input(
        f"Type {label.lower()}",
        min_value=minimum,
        max_value=maximum,
        step=step,
        key=number_key,
        on_change=_sync_slider_from_scalar,
        args=(key,),
    )
    return int(st.session_state[slider_key])


def _sync_range_from_slider(key: str) -> None:
    low, high = st.session_state[f"{key}_slider"]
    st.session_state[f"{key}_min"] = low
    st.session_state[f"{key}_max"] = high


def _sync_range_from_min(key: str) -> None:
    low = st.session_state[f"{key}_min"]
    high = st.session_state[f"{key}_max"]
    if low > high:
        high = low
        st.session_state[f"{key}_max"] = high
    st.session_state[f"{key}_slider"] = (low, high)


def _sync_range_from_max(key: str) -> None:
    low = st.session_state[f"{key}_min"]
    high = st.session_state[f"{key}_max"]
    if high < low:
        low = high
        st.session_state[f"{key}_min"] = low
    st.session_state[f"{key}_slider"] = (low, high)


def synced_range_filter(
    frame: pd.DataFrame,
    label: str,
    column: str,
    key: str,
    *,
    is_rating: bool = False,
) -> tuple[int | float, int | float] | None:
    """Offer an optional numeric range using both a slider and typed bounds."""
    enabled = st.toggle(f"Filter by {label.lower()}", key=f"{key}_enabled")
    if not enabled:
        return None

    values = pd.to_numeric(frame[column], errors="coerce").replace(
        [np.inf, -np.inf], np.nan
    ).dropna()
    if values.empty:
        st.caption(f"No values are available for {label.lower()}.")
        return None

    if is_rating:
        lower_bound, upper_bound, step = 0.0, 1.0, 0.01
    else:
        lower_bound = int(np.floor(values.min()))
        upper_bound = int(np.ceil(values.max()))
        step = max(1, (upper_bound - lower_bound) // 100)

    if lower_bound == upper_bound:
        return lower_bound, upper_bound

    range_key = f"{key}_slider"
    min_key = f"{key}_min"
    max_key = f"{key}_max"
    default = (lower_bound, upper_bound)
    st.session_state.setdefault(range_key, default)
    st.session_state.setdefault(min_key, lower_bound)
    st.session_state.setdefault(max_key, upper_bound)

    low, high = st.session_state[range_key]
    low = min(upper_bound, max(lower_bound, low))
    high = min(upper_bound, max(low, high))
    st.session_state[range_key] = (low, high)
    st.session_state[min_key] = low
    st.session_state[max_key] = high

    st.slider(
        label,
        min_value=lower_bound,
        max_value=upper_bound,
        step=step,
        key=range_key,
        on_change=_sync_range_from_slider,
        args=(key,),
    )
    lower_input, upper_input = st.columns(2)
    lower_input.number_input(
        f"{label} minimum",
        min_value=lower_bound,
        max_value=upper_bound,
        step=step,
        key=min_key,
        on_change=_sync_range_from_min,
        args=(key,),
    )
    upper_input.number_input(
        f"{label} maximum",
        min_value=lower_bound,
        max_value=upper_bound,
        step=step,
        key=max_key,
        on_change=_sync_range_from_max,
        args=(key,),
    )
    return st.session_state[range_key]


@st.cache_data(show_spinner="Validating the prediction model by book…")
def train_rating_model(
    frame: pd.DataFrame,
    rating_column: str,
    votes_column: str,
    minimum_votes: int,
):
    """Fit an ANCOVA-style linear model and evaluate it with grouped CV."""
    numeric_features = [rating_column, "pages_book_combined", "year_book_combined"]
    categorical_features = ["form_group"]
    feature_columns = numeric_features + categorical_features

    training = frame.copy()
    training["_book_cluster"] = book_clusters(training)
    training = training.dropna(subset=[rating_column, "rating_tmdb"])
    training = training.loc[
        (training[votes_column] >= minimum_votes)
        & (training["votes_tmdb"] >= MIN_FILM_VOTES)
    ]
    training = training.replace([np.inf, -np.inf], np.nan)
    features = training[feature_columns].copy()
    target = training["rating_tmdb"].astype(float)
    groups = training["_book_cluster"].astype(str)

    unique_books = groups.nunique()
    if len(training) < 10 or unique_books < 3:
        raise ValueError("There are too few eligible books to train and validate a model.")

    numeric_pipeline = Pipeline([("imputer", SimpleImputer(strategy="median"))])
    categorical_pipeline = Pipeline(
        [
            ("imputer", SimpleImputer(strategy="most_frequent")),
            ("onehot", OneHotEncoder(handle_unknown="ignore", drop="first")),
        ]
    )
    preparation = ColumnTransformer(
        [
            ("numeric", numeric_pipeline, numeric_features),
            ("categorical", categorical_pipeline, categorical_features),
        ]
    )
    model = Pipeline(
        [("prepare", preparation), ("regression", LinearRegression())]
    )

    folds = min(5, unique_books)
    splitter = GroupKFold(n_splits=folds)
    out_of_fold = cross_val_predict(
        model, features, target, cv=splitter, groups=groups
    )
    mae = float(mean_absolute_error(target, out_of_fold))
    r_squared = float(r2_score(target, out_of_fold))
    error_90 = float(np.quantile(np.abs(target.to_numpy() - out_of_fold), 0.90))
    baseline = DummyRegressor(strategy="mean")
    baseline_out_of_fold = cross_val_predict(
        baseline, features, target, cv=splitter, groups=groups
    )
    baseline_mae = float(mean_absolute_error(target, baseline_out_of_fold))

    model.fit(features, target)
    return model, len(training), int(unique_books), mae, baseline_mae, r_squared, error_90


def rating_source_controls(key: str) -> tuple[str, str, int]:
    """Render source and book-vote controls in the sidebar."""
    with st.sidebar:
        label = st.selectbox(
            "Book rating source", list(RATING_SOURCES), key=f"{key}_source"
        )
        rating_column, votes_column = RATING_SOURCES[label]
        max_votes = int(
            max(100, min(1000, pd.to_numeric(data[votes_column], errors="coerce").max()))
        )
        minimum_votes = synced_scalar_filter(
            "Minimum book votes",
            0,
            max_votes,
            min(20, max_votes),
            f"{key}_min_votes_{votes_column}",
            step=5 if max_votes >= 5 else 1,
        )
    return rating_column, votes_column, minimum_votes


def add_display_columns(frame: pd.DataFrame) -> pd.DataFrame:
    """Add decade labels used for app filtering and color groups."""
    result = frame.copy()
    book_year = pd.to_numeric(result["year_book_combined"], errors="coerce")
    film_year = pd.to_datetime(result["date_tmdb"], errors="coerce").dt.year
    result["film_year"] = film_year
    result["publication_decade"] = (book_year // 10 * 10).astype("Int64").astype("string")
    result["film_decade"] = (film_year // 10 * 10).astype("Int64").astype("string")
    result["publication_decade"] = result["publication_decade"].fillna("Unknown") + "s"
    result["film_decade"] = result["film_decade"].fillna("Unknown") + "s"
    result["mpaa_group"] = result["mpaa_tmdb"].fillna("Unknown")
    return result


def run_explorer(
    frame: pd.DataFrame,
    rating_column: str,
    votes_column: str,
    minimum_votes: int,
) -> None:
    st.header("Explore")
    display_data = add_display_columns(frame)

    with st.sidebar:
        forms = sorted(display_data["form_group"].dropna().unique().tolist())
        selected_forms = st.pills(
            "Book form", forms, selection_mode="multi", default=forms
        )
        mpaa_values = sorted(display_data["mpaa_group"].dropna().unique().tolist())
        selected_mpaa = st.pills(
            "Film rating (MPAA)", mpaa_values, selection_mode="multi", default=mpaa_values
        )
        title_search = st.text_input(
            "Search book, film, author, or director", key="explore_title_search"
        ).strip()
        with st.expander("More filters", expanded=False):
            year_range = synced_range_filter(
                display_data, "Publication year", "year_book_combined", "explore_year"
            )
            film_year_range = synced_range_filter(
                display_data, "Film release year", "film_year", "explore_film_year"
            )
            page_range = synced_range_filter(
                display_data, "Book length (pages)", "pages_book_combined", "explore_pages"
            )
            runtime_range = synced_range_filter(
                display_data, "Film runtime (minutes)", "runtime_tmdb", "explore_runtime"
            )
            book_rating_range = synced_range_filter(
                display_data, "Book rating", rating_column, "explore_book_rating", is_rating=True
            )
            film_rating_range = synced_range_filter(
                display_data, "Film rating", "rating_tmdb", "explore_film_rating", is_rating=True
            )
            budget_range = synced_range_filter(
                display_data, "Film budget", "budget_tmdb", "explore_budget"
            )
            revenue_range = synced_range_filter(
                display_data, "Film revenue", "revenue_tmdb", "explore_revenue"
            )
            st.caption("Genre is not included in the current dataset.")
        color_choices = {
            "No grouping": None,
            "Book form": "form_group",
            "Publication decade": "publication_decade",
            "Film release decade": "film_decade",
            "MPAA rating": "mpaa_group",
        }
        color_label = st.selectbox(
            "Color points by", list(color_choices), key="explore_color_by"
        )
        color_column = color_choices[color_label]

    plot_data = display_data.dropna(subset=[rating_column, "rating_tmdb"]).copy()
    plot_data = plot_data.loc[
        plot_data["form_group"].isin(selected_forms)
        & plot_data["mpaa_group"].isin(selected_mpaa)
        & (plot_data[votes_column] >= minimum_votes)
        & (plot_data["votes_tmdb"] >= MIN_FILM_VOTES)
    ]
    for column, value_range in (
        ("year_book_combined", year_range),
        ("film_year", film_year_range),
        ("pages_book_combined", page_range),
        ("runtime_tmdb", runtime_range),
        (rating_column, book_rating_range),
        ("rating_tmdb", film_rating_range),
        ("budget_tmdb", budget_range),
        ("revenue_tmdb", revenue_range),
    ):
        if value_range is not None:
            numeric_values = pd.to_numeric(plot_data[column], errors="coerce")
            plot_data = plot_data.loc[numeric_values.between(*value_range)]
    if title_search:
        searchable = [
            "title_book_combined", "title_tmdb", "author_book_combined", "director_tmdb"
        ]
        matches = pd.Series(False, index=plot_data.index)
        for column in searchable:
            matches |= plot_data[column].astype("string").str.contains(
                title_search, case=False, regex=False, na=False
            )
        plot_data = plot_data.loc[matches]

    if plot_data.empty:
        st.info("No records match these filters. Try lowering the vote minimum or widening a range.")
        return

    overall = cached_association(
        plot_data,
        rating_column,
        votes_column,
        0,
        300,
    )
    metric_left, metric_middle, metric_right = st.columns(3)
    metric_left.metric("Matched adaptations", f"{overall.n:,}")
    metric_middle.metric(
        "Pearson correlation",
        "Not available" if overall.pearson_r is None else f"{overall.pearson_r:.2f}",
    )
    metric_right.metric(
        "Spearman correlation",
        "Not available" if overall.spearman_rho is None else f"{overall.spearman_rho:.2f}",
    )
    if overall.pearson_ci:
        with st.expander("Correlation details"):
            st.write(
                f"95% book-cluster bootstrap interval for Pearson r: "
                f"{overall.pearson_ci[0]:.2f} to {overall.pearson_ci[1]:.2f}."
            )

    chart_data = pd.DataFrame(
        {
            "Book": plot_data["title_book_combined"].fillna("Unknown"),
            "Film": plot_data["title_tmdb"].fillna("Unknown"),
            "Author": plot_data["author_book_combined"].fillna("Unknown"),
            "Director": plot_data["director_tmdb"].fillna("Unknown"),
            "Book rating": plot_data[rating_column],
            "Film rating": plot_data["rating_tmdb"],
            "Form": plot_data["form_group"].fillna("Unknown"),
            "Publication decade": plot_data["publication_decade"],
            "Film decade": plot_data["film_decade"],
            "Pages": plot_data["pages_book_combined"],
            "Runtime": plot_data["runtime_tmdb"],
            "MPAA": plot_data["mpaa_group"],
            "Color group": (
                plot_data[color_column].fillna("Unknown").astype(str)
                if color_column is not None
                else "All records"
            ),
        }
    ).reset_index(drop=True)
    tooltip_fields = [
        "Book", "Film", "Author", "Director", "Book rating", "Film rating",
        "Form", "Publication decade", "Film decade", "Pages", "Runtime", "MPAA",
    ]
    datasets = [{"source": chart_data}]
    series = []
    chart_palette = st.get_option("theme.chartCategoricalColors") or [
        "#0068c9", "#83c9ff", "#ff2b2b", "#ffabab", "#29b09d",
        "#7defa1", "#ff8700", "#ffd16a", "#6d3fc0", "#d5dae5",
    ]
    groups = sorted(chart_data["Color group"].astype(str).unique())
    for index, group_name in enumerate(groups):
        group_color = chart_palette[index % len(chart_palette)]
        group_mask = chart_data["Color group"].astype(str).eq(group_name)
        group_points = chart_data.loc[group_mask]
        trend_line = None
        if group_points["Book rating"].nunique() >= 2:
            slope, intercept = np.polyfit(
                group_points["Book rating"].astype(float),
                group_points["Film rating"].astype(float),
                deg=1,
            )
            x_start = float(group_points["Book rating"].min())
            x_end = float(group_points["Book rating"].max())
            trend_line = {
                "silent": True,
                "symbol": ["none", "none"],
                "label": {"show": False},
                "itemStyle": {"color": group_color},
                "lineStyle": {"type": "dashed", "width": 2, "color": group_color},
                "data": [
                    [
                        {"coord": [x_start, float(slope * x_start + intercept)]},
                        {"coord": [x_end, float(slope * x_end + intercept)]},
                    ]
                ],
            }
        datasets.append(
            {
                "transform": {
                    "type": "filter",
                    "config": {"dimension": "Color group", "=": group_name},
                }
            }
        )
        scatter_series = {
            "type": "scatter",
            "name": group_name if color_column is not None else "Adaptations",
            "datasetIndex": index + 1,
            "symbolSize": 9,
            "itemStyle": {"color": group_color},
            "encode": {
                "x": "Book rating",
                "y": "Film rating",
                "itemName": "Book",
                "tooltip": tooltip_fields,
            },
        }
        if trend_line is not None:
            scatter_series["markLine"] = trend_line
        series.append(scatter_series)
    chart_options = {
        "color": chart_palette,
        "dataset": datasets,
        "tooltip": {"trigger": "item", "confine": True},
        "legend": {"show": color_column is not None},
        "xAxis": {"type": "value", "min": 0, "max": 1, "name": "Book rating (0-1)"},
        "yAxis": {"type": "value", "min": 0, "max": 1, "name": "Film rating (0-1)"},
        "series": series,
    }
    grouped_results = []
    if color_column is not None:
        for group_name, group in plot_data.groupby(color_column, dropna=False):
            result = analyze_rating_relationship(
                group,
                book_rating_column=rating_column,
                book_votes_column=votes_column,
                minimum_book_votes=0,
                minimum_film_votes=0,
                bootstrap_replicates=0,
            )
            grouped_results.append(
                {
                    "Group": group_name,
                    "Adaptations": result.n,
                    "Books": result.n_books,
                    "Pearson r": result.pearson_r,
                    "Spearman rho": result.spearman_rho,
                }
            )

    def show_chart() -> None:
        st.echarts_chart(
            chart_options,
            width=600,
            height=600,
            alt="Book rating versus film rating; hover over a point to see book and film titles, contributor, and ratings.",
        )
        st.caption("Dashed lines are least-squares fits for the visible points in each color group.")

    if color_column is None:
        show_chart()
    else:
        chart_column, summary_column = st.columns([2, 1], vertical_alignment="top")
        with chart_column:
            show_chart()
        with summary_column:
            st.subheader(f"By {color_label.lower()}")
            if grouped_results:
                st.dataframe(pd.DataFrame(grouped_results), hide_index=True, width="stretch")
            else:
                st.caption("No groups match the current filters.")

    with st.expander("Do book-form groups have different average film ratings? (one-way ANOVA)"):
        per_book = plot_data.copy()
        per_book["_book_cluster"] = book_clusters(per_book)
        per_book = (
            per_book.groupby("_book_cluster", as_index=False)
            .agg(
                form_group=("form_group", lambda values: values.mode().iloc[0]),
                rating_tmdb=("rating_tmdb", "mean"),
            )
        )
        supported_forms = per_book["form_group"].value_counts()
        supported_forms = supported_forms[supported_forms >= 2].index
        anova_books = per_book.loc[per_book["form_group"].isin(supported_forms)]
        form_groups = [
            group["rating_tmdb"].to_numpy()
            for _, group in anova_books.groupby("form_group")
        ]
        if len(form_groups) < 2:
            st.info("At least two form groups with two or more distinct books are needed.")
        else:
            f_stat, p_value = f_oneway(*form_groups)
            grand_mean = anova_books["rating_tmdb"].mean()
            between = sum(
                len(group) * (group.mean() - grand_mean) ** 2 for group in form_groups
            )
            total = ((anova_books["rating_tmdb"] - grand_mean) ** 2).sum()
            eta_squared = float(between / total) if total else 0.0
            st.write(
                f"F = {f_stat:.2f}, p = {p_value:.3g}, eta-squared = {eta_squared:.3f}"
            )
            st.caption("One mean rating per title-author cluster; this comparison does not adjust for other book differences.")
            form_summary = (
                anova_books.groupby("form_group")["rating_tmdb"]
                .agg(Books="size", Mean="mean", Median="median")
                .sort_values("Mean", ascending=False)
            )
            st.dataframe(form_summary, width="stretch")


def get_model_training_data(
    frame: pd.DataFrame, rating_column: str, votes_column: str, minimum_votes: int
):
    data = frame.copy()
    data["_book_cluster"] = book_clusters(data)
    data = data.dropna(subset=[rating_column, "rating_tmdb"])
    data = data.loc[
        (data[votes_column] >= minimum_votes)
        & (data["votes_tmdb"] >= MIN_FILM_VOTES)
    ]
    if data.empty:
        return data
    return data.replace([np.inf, -np.inf], np.nan)


def numeric_distance(values: pd.Series, new_value: float) -> pd.Series:
    values = pd.to_numeric(values, errors="coerce")
    minimum, maximum = values.min(), values.max()
    spread = maximum - minimum if pd.notna(maximum) and pd.notna(minimum) else 0
    if not spread:
        spread = 1.0
    filled = values.fillna(values.median())
    return (filled - new_value).abs() / spread


def render_prediction_inputs(
    frame: pd.DataFrame,
    rating_column: str,
    votes_column: str,
    minimum_votes: int,
) -> tuple[pd.DataFrame, dict[str, float | int | str] | None]:
    eligible = get_model_training_data(frame, rating_column, votes_column, minimum_votes)
    if len(eligible) < 10:
        return eligible, None

    rating_median = float(eligible[rating_column].median())
    pages_values = pd.to_numeric(eligible["pages_book_combined"], errors="coerce").dropna()
    pages_median = int(pages_values.median()) if len(pages_values) else 250
    years = pd.to_numeric(eligible["year_book_combined"], errors="coerce").dropna()
    year_min = int(max(1400, years.min())) if len(years) else 1800
    year_max = int(min(pd.Timestamp.now().year, years.max())) if len(years) else pd.Timestamp.now().year
    if year_min > year_max:
        year_min = year_max
    form_values = sorted(eligible["form_group"].dropna().unique().tolist())
    if not form_values:
        form_values = ["other"]

    page_max = max(5000, pages_median * 2)
    default_year = min(year_max, max(year_min, int(years.median()) if len(years) else year_min))
    with st.sidebar.expander("Book inputs for prediction and matching", expanded=False):
        st.caption("These values are shared by the Predict and Find similar tabs.")
        book_rating = st.slider(
            "Book rating (0-1)", 0.0, 1.0, min(1.0, max(0.0, rating_median)), 0.01,
            key="prediction_book_rating",
        )
        pages = st.number_input(
            "Book length (pages)", min_value=1, max_value=page_max,
            value=max(1, pages_median), step=10, key="prediction_pages",
        )
        publication_year = st.number_input(
            "Publication year", min_value=year_min, max_value=year_max,
            value=default_year, step=1, key="prediction_year",
        )
        form = st.selectbox("Book form", form_values, key="prediction_form")

    return eligible, {
        "book_rating": float(book_rating),
        "pages": int(pages),
        "publication_year": int(publication_year),
        "form": str(form),
    }


def run_predictor(
    eligible: pd.DataFrame,
    rating_column: str,
    votes_column: str,
    minimum_votes: int,
    inputs: dict[str, float | int | str] | None,
) -> None:
    st.header("Predict")
    if inputs is None:
        st.warning("Too few records match the selected source and vote threshold.")
        return
    new_book = pd.DataFrame(
        [{
            rating_column: inputs["book_rating"],
            "pages_book_combined": inputs["pages"],
            "year_book_combined": inputs["publication_year"],
            "form_group": inputs["form"],
        }]
    )
    try:
        (
            model,
            training_n,
            book_n,
            mae,
            baseline_mae,
            r_squared,
            error_90,
        ) = train_rating_model(eligible, rating_column, votes_column, minimum_votes)
    except ValueError as exc:
        st.warning(str(exc))
        return
    prediction = float(np.clip(model.predict(new_book)[0], 0, 1))
    low = float(np.clip(prediction - error_90, 0, 1))
    high = float(np.clip(prediction + error_90, 0, 1))
    result_left, result_right = st.columns(2)
    result_left.metric("Predicted film rating", f"{prediction:.3f} / 1.00")
    result_right.metric("Approx. 90% error band", f"{low:.3f}–{high:.3f}")
    with st.expander("Model details"):
        st.write(
            f"Grouped CV MAE: {mae:.3f} (mean baseline: {baseline_mae:.3f}); "
            f"R²: {r_squared:.3f}. Trained on {training_n:,} adaptations from "
            f"{book_n:,} title-author clusters."
        )
        st.caption(
            "The model learns from existing adaptations. The error band uses held-out residuals "
            "and is not a guaranteed prediction interval."
        )


def run_similar(
    eligible: pd.DataFrame,
    rating_column: str,
    inputs: dict[str, float | int | str] | None,
) -> None:
    st.header("Find similar")
    if inputs is None:
        st.warning("Too few records match the selected source and vote threshold.")
        return
    book_rating = inputs["book_rating"]
    pages = inputs["pages"]
    publication_year = inputs["publication_year"]
    form = inputs["form"]
    neighbors = eligible.copy()
    neighbors["_book_cluster"] = book_clusters(neighbors)
    numeric_features = [rating_column, "pages_book_combined", "year_book_combined"]
    distances = []
    for column, value in zip(numeric_features, [book_rating, pages, publication_year]):
        distances.append(numeric_distance(neighbors[column], value))
    categorical_distance = neighbors["form_group"].fillna("Unknown").ne(form).astype(float)
    distance_frame = pd.concat(distances + [categorical_distance], axis=1)
    neighbors["similarity_distance"] = distance_frame.mean(axis=1)
    neighbors = neighbors.sort_values(
        ["similarity_distance", "votes_tmdb"], ascending=[True, False]
    )
    neighbors = neighbors.drop_duplicates("_book_cluster").head(5)
    if neighbors.empty:
        st.info("No existing examples match these filters.")
        return
    st.subheader("Closest existing adaptations")
    st.caption("Lower distance means a closer match.")
    st.dataframe(
        neighbors[
            [
                "title_book_combined",
                "author_book_combined",
                "title_tmdb",
                "form_group",
                rating_column,
                "pages_book_combined",
                "year_book_combined",
                "rating_tmdb",
                "votes_tmdb",
                "similarity_distance",
            ]
        ].rename(
            columns={
                "title_book_combined": "Book",
                "author_book_combined": "Author",
                "title_tmdb": "Film",
                "form_group": "Form",
                rating_column: "Book rating",
                "pages_book_combined": "Pages",
                "year_book_combined": "Publication year",
                "rating_tmdb": "Film rating",
                "votes_tmdb": "Film votes",
                "similarity_distance": "Distance",
            }
        ),
        hide_index=True,
        width="stretch",
    )


try:
    data = load_data()
except FileNotFoundError:
    st.error("Could not find data/coverage_clean.csv. Run the package cleaning command first.")
    st.stop()

st.title("Do good books make good movies?")
st.caption("Explore ratings or try a prediction.")
rating_column, votes_column, minimum_votes = rating_source_controls("app")
eligible, prediction_inputs = render_prediction_inputs(
    data, rating_column, votes_column, minimum_votes
)
explore_tab, predict_tab, similar_tab = st.tabs(
    ["Explore", "Predict", "Find similar"], key="app_view", on_change="rerun"
)
with explore_tab:
    if explore_tab.open:
        run_explorer(data, rating_column, votes_column, minimum_votes)
with predict_tab:
    if predict_tab.open:
        run_predictor(
            eligible, rating_column, votes_column, minimum_votes, prediction_inputs
        )
with similar_tab:
    if similar_tab.open:
        run_similar(eligible, rating_column, prediction_inputs)
