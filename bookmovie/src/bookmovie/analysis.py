"""Statistical summaries for book and film rating relationships."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

import numpy as np
import pandas as pd


@dataclass(frozen=True)
class RatingAssociation:
    """Association between one book-rating measure and film ratings.

    Ratings are paired by row. Confidence intervals use a percentile bootstrap;
    when a book identifier is available, whole-book clusters are resampled so
    multiple adaptations of one title are not treated as independent books.
    """

    n: int
    n_books: int
    book_rating_column: str
    film_rating_column: str
    pearson_r: float | None
    pearson_ci: tuple[float, float] | None
    spearman_rho: float | None
    spearman_ci: tuple[float, float] | None
    film_rating_change_per_0_1_book_rating: float | None
    film_rating_change_ci: tuple[float, float] | None
    bootstrap_replicates: int
    confidence_level: float

    def to_dict(self) -> dict[str, Any]:
        """Return the results as a plain dictionary for reports and apps."""
        return asdict(self)


def _pearson(x: np.ndarray, y: np.ndarray) -> float:
    """Return Pearson's r, or NaN when either input has no variation."""
    x_centered = x - x.mean()
    y_centered = y - y.mean()
    denominator = np.sqrt(
        np.dot(x_centered, x_centered) * np.dot(y_centered, y_centered)
    )
    if denominator == 0:
        return float("nan")
    return float(np.dot(x_centered, y_centered) / denominator)


def _slope_per_tenth(x: np.ndarray, y: np.ndarray) -> float:
    """Return the unadjusted OLS change in film score per 0.1 book-score rise."""
    x_centered = x - x.mean()
    denominator = np.dot(x_centered, x_centered)
    if denominator == 0:
        return float("nan")
    slope = np.dot(x_centered, y - y.mean()) / denominator
    return float(slope * 0.1)


def _book_clusters(
    frame: pd.DataFrame, cluster_column: str | None
) -> pd.Series | None:
    """Choose explicit book IDs, or a normalized title-author proxy."""
    if cluster_column is not None:
        if cluster_column not in frame:
            raise ValueError(f"Cluster column {cluster_column!r} is not in the data.")
        return frame[cluster_column].astype("string").fillna("<missing>")

    if "title_book_combined" not in frame:
        return None

    title = frame["title_book_combined"].astype("string").str.strip().str.casefold()
    if "author_book_combined" in frame:
        author = (
            frame["author_book_combined"]
            .astype("string")
            .str.strip()
            .str.casefold()
        )
        return title.fillna("<missing>") + "\x1f" + author.fillna("<missing>")
    return title.fillna("<missing>")


def analyze_rating_relationship(
    data: pd.DataFrame,
    book_rating_column: str = "rating_book_combined_weighted",
    film_rating_column: str = "rating_tmdb",
    *,
    book_votes_column: str | None = "votes_book_combined",
    film_votes_column: str | None = "votes_tmdb",
    minimum_book_votes: int = 0,
    minimum_film_votes: int = 20,
    cluster_column: str | None = None,
    confidence_level: float = 0.95,
    bootstrap_replicates: int = 1000,
    random_state: int = 42,
) -> RatingAssociation:
    """Measure the association between paired book and film ratings.

    Pearson's r summarizes the linear relationship; Spearman's rho summarizes
    the monotonic relationship. The OLS slope is reported as the expected
    change in normalized film rating for a 0.1 increase in normalized book
    rating. Bootstrap intervals resample books, using title plus author as a
    proxy when ``cluster_column`` is not supplied and those fields are present.

    Vote thresholds define an optional sensitivity subset. This is descriptive
    association, not an estimate that book quality causes film quality.
    Ratings should be on the same normalized 0-1 scale, as in
    ``data/coverage_clean.csv``.
    """
    if book_rating_column not in data or film_rating_column not in data:
        raise ValueError("Both requested rating columns must be present in the data.")
    if minimum_book_votes < 0 or minimum_film_votes < 0:
        raise ValueError("Minimum vote thresholds must be non-negative.")
    if not 0 < confidence_level < 1:
        raise ValueError("confidence_level must be between 0 and 1.")
    if bootstrap_replicates < 0:
        raise ValueError("bootstrap_replicates must be non-negative.")

    required = [book_rating_column, film_rating_column]
    if minimum_book_votes > 0:
        if book_votes_column is None or book_votes_column not in data:
            raise ValueError("A valid book_votes_column is required for this threshold.")
        required.append(book_votes_column)
    if minimum_film_votes > 0:
        if film_votes_column is None or film_votes_column not in data:
            raise ValueError("A valid film_votes_column is required for this threshold.")
        required.append(film_votes_column)

    pairs = data[required].copy()
    clusters = _book_clusters(data, cluster_column)
    if clusters is None:
        pairs["_book_cluster"] = np.arange(len(data))
    else:
        pairs["_book_cluster"] = clusters.to_numpy()
    for column in required:
        pairs[column] = pd.to_numeric(pairs[column], errors="coerce")
    pairs = pairs.replace([np.inf, -np.inf], np.nan).dropna(
        subset=[book_rating_column, film_rating_column]
    )
    if minimum_book_votes > 0:
        pairs = pairs.loc[pairs[book_votes_column] >= minimum_book_votes]
    if minimum_film_votes > 0:
        pairs = pairs.loc[pairs[film_votes_column] >= minimum_film_votes]

    x = pairs[book_rating_column].to_numpy(dtype=float)
    y = pairs[film_rating_column].to_numpy(dtype=float)
    n = len(pairs)
    cluster_values = pairs["_book_cluster"].astype(str).to_numpy()

    n_books = int(pd.Series(cluster_values).nunique()) if n else 0
    if n < 2:
        pearson_r = spearman_rho = slope = None
    else:
        pearson_r = _finite_or_none(_pearson(x, y))
        ranked_x = pd.Series(x).rank(method="average").to_numpy()
        ranked_y = pd.Series(y).rank(method="average").to_numpy()
        spearman_rho = _finite_or_none(_pearson(ranked_x, ranked_y))
        slope = _finite_or_none(_slope_per_tenth(x, y))

    pearson_values: list[float] = []
    spearman_values: list[float] = []
    slope_values: list[float] = []
    if n >= 3 and bootstrap_replicates:
        rng = np.random.default_rng(random_state)
        group_codes, group_indices = np.unique(cluster_values, return_inverse=True)
        groups = [
            np.flatnonzero(group_indices == code) for code in range(len(group_codes))
        ]
        if len(groups) > 1:
            for _ in range(bootstrap_replicates):
                sampled_groups = rng.integers(0, len(groups), size=len(groups))
                indices = np.concatenate([groups[index] for index in sampled_groups])
                xb, yb = x[indices], y[indices]
                pearson_values.append(_pearson(xb, yb))
                spearman_values.append(
                    _pearson(
                        pd.Series(xb).rank(method="average").to_numpy(),
                        pd.Series(yb).rank(method="average").to_numpy(),
                    )
                )
                slope_values.append(_slope_per_tenth(xb, yb))

    return RatingAssociation(
        n=n,
        n_books=n_books,
        book_rating_column=book_rating_column,
        film_rating_column=film_rating_column,
        pearson_r=pearson_r,
        pearson_ci=_bootstrap_interval(pearson_values, confidence_level),
        spearman_rho=spearman_rho,
        spearman_ci=_bootstrap_interval(spearman_values, confidence_level),
        film_rating_change_per_0_1_book_rating=slope,
        film_rating_change_ci=_bootstrap_interval(slope_values, confidence_level),
        bootstrap_replicates=bootstrap_replicates,
        confidence_level=confidence_level,
    )


def compare_rating_sources(
    data: pd.DataFrame,
    book_rating_columns: tuple[str, ...] = (
        "rating_OL",
        "rating_HC",
        "rating_book_combined",
        "rating_book_combined_weighted",
    ),
    **analysis_options: Any,
) -> pd.DataFrame:
    """Compare film-rating associations across book-rating sources.

    Returns one row per available book-rating column with pair counts,
    correlations, bootstrap intervals, and the unadjusted slope.
    """
    results = []
    for column in book_rating_columns:
        if column not in data:
            continue
        options = dict(analysis_options)
        source_vote_columns = {
            "rating_OL": "votes_OL",
            "rating_HC": "votes_HC",
            "rating_book_combined": "votes_book_combined",
            "rating_book_combined_weighted": "votes_book_combined",
        }
        options.setdefault("book_votes_column", source_vote_columns.get(column))
        result = analyze_rating_relationship(
            data,
            book_rating_column=column,
            **options,
        )
        results.append(result.to_dict())
    return pd.DataFrame(results)


def _bootstrap_interval(
    values: list[float], confidence_level: float
) -> tuple[float, float] | None:
    finite = np.asarray(values, dtype=float)
    finite = finite[np.isfinite(finite)]
    if finite.size == 0:
        return None
    alpha = (1 - confidence_level) / 2
    lower, upper = np.quantile(finite, [alpha, 1 - alpha])
    return float(lower), float(upper)


def _finite_or_none(value: float) -> float | None:
    return float(value) if np.isfinite(value) else None
