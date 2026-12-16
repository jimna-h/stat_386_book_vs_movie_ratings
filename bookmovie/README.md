# bookmovie

Python package for collecting Wikidata book-to-film adaptations and enriching
them with TMDb, Open Library, and Hardcover data.

From the repository root, add `TMDB_API_KEY` and `HARDCOVER_API_KEY` to a local
`.env` file, then run:

```sh
uv run --project bookmovie bookmovie --user-email you@example.com
```

The command fetches all matching Wikidata pairs and writes them to
`data/raw/wikidata_pairs.csv`, then enriches up to 50 rows by default and writes
them to `data/coverage_sample.csv`. Set `--sample-size` to a larger number to
enrich more pairs. Both default output files are overwritten on each run.
Paths are relative to the current working directory and can be changed with
`--raw-csv` and `--output-csv`. Use `--help` to see the available options,
including `--env-file`, `--start-row`, and `--sample-size`.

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

See the [project package documentation](../package.qmd) for the full workflow,
cleaning rules, command options, and analysis details.

The collector requires `--user-email` and includes that address in its request
User-Agent, for example `bookmovie/0.1.0 (mailto:you@example.com)`. The email is
provided at run time and is not stored in the package.
