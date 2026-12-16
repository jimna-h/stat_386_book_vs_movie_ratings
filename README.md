# Book and Movie Ratings

Project materials for the STAT 386 book-to-film adaptation analysis: a Python
package, Streamlit app, analysis report, and Quarto documentation site. GitHub
Actions publishes the site to GitHub Pages.

## Render locally

Install [Quarto](https://quarto.org/docs/get-started/) and Python 3.12 or
later, then from the repository root run:

```sh
python -m pip install -r requirements-report.txt
python -m ipykernel install --user --name python3 --display-name "Python 3 (report)" --replace
quarto render
```

The generated site is written to `_site/`. To preview it locally, run `quarto preview`.

## Run the Streamlit app

The published app is available at <https://filmadaptations.streamlit.app>.

From the repository root, run:

```sh
uv run --project bookmovie --extra app streamlit run app/streamlit_app.py
```

The app includes an interactive ratings explorer, a cross-validated rating
predictor, and a nearest-adaptation finder. Streamlit and model dependencies
are declared in the `app` extra in `bookmovie/pyproject.toml`;
`app/requirements.txt` installs that extra when
deploying the app from Streamlit Community Cloud.

The package workflows read and write CSV files under `data/`. The repository
includes the current data snapshots. Run
`uv run --project bookmovie bookmovie --user-email you@example.com` to collect
a refreshed snapshot and
`uv run --project bookmovie bookmovie-clean-data` to recreate the analysis
cohort. The collector overwrites its default raw and prepared CSVs. Its
Wikidata query has no row limit; enrichment processes 50 pairs by default.
See [package documentation](package.qmd) for API key setup and collection
options.

## Layout

- `app/`: Streamlit application
- `bookmovie/`: Python package for collection, cleaning, and analysis
- `*.qmd` and `_quarto.yml`: report, documentation pages, and site configuration
- `data/`: source and derived datasets
- `scripts/`: supplemental exploratory R analyses
- `notebooks/`: exploratory notebook
- `docs/`: project reference PDFs
