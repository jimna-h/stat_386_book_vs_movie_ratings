# bookmovie

Python package for collecting Wikidata book-to-film adaptations and enriching
them with TMDb, Open Library, and Hardcover data.

From the repository root, add `TMDB_API_KEY` and `HARDCOVER_API_KEY` to `.env`,
then run:

```sh
uv run --project bookmovie bookmovie
```

The command fetches Wikidata pairs, writes them to
`data/raw/wikidata_pairs.csv`, enriches up to 50 rows, and writes
`data/coverage_sample.csv`. Paths are relative to the current working directory
and can be changed with `--raw-csv` and `--output-csv`. Use `--help` to see the
available options.

To clean the coverage data and create the filtered analysis cohort, run:

```sh
uv run --project bookmovie bookmovie-clean-data
```

This reads `data/coverage_sample.csv`, leaves it unchanged, and writes
`data/coverage_clean.csv`. Use `--input-csv` and `--output-csv` to select other
paths.

The package also exposes `clean_frame`, `analyze_rating_relationship`, and
`compare_rating_sources` for use in Python code. For example:

```python
import pandas as pd
from bookmovie import analyze_rating_relationship

data = pd.read_csv("data/coverage_clean.csv")
result = analyze_rating_relationship(data, minimum_book_votes=20)
print(result.to_dict())
```

The rating estimates describe association in the matched sample and do not
establish that book quality causes film quality.

HTTP requests identify the package as `bookmovie/0.1.0` and use the project
maintainer email from the package metadata as the contact address. Set
`BOOKMOVIE_USER_AGENT` to override this value.
