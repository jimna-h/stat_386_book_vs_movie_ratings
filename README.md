# Book and Movie Ratings

Quarto website source for the STAT 386 final project. The site is configured for GitHub Pages deployment through GitHub Actions.

## Render locally

Install [Quarto](https://quarto.org/docs/get-started/) and Python 3.12 or
later, then from the repository root run:

```sh
python -m pip install -r requirements-report.txt
python -m ipykernel install --user --name python3 --display-name "Python 3 (report)"
quarto render
```

The generated site is written to `_site/`. To preview it locally, run `quarto preview`.

## Run the Streamlit app

The published app is available at <https://filmadaptations.streamlit.app>.

From the repository root, run:

```sh
uv run --project bookmovie streamlit run app/streamlit_app.py
```

The app includes an interactive ratings explorer, a cross-validated rating
predictor, and a nearest-adaptation finder. Streamlit and model dependencies
are declared in `bookmovie/pyproject.toml`; `app/requirements.txt` is used when
deploying the app from Streamlit Community Cloud.

The package workflows read and write CSV files under `data/`. The repository
includes the current data snapshots. Run `uv run --project bookmovie bookmovie`
to collect a refreshed snapshot and
`uv run --project bookmovie bookmovie-clean-data` to recreate the analysis
cohort. The current Wikidata query is limited to 25 pairs per collection run.
See [package documentation](package.qmd) for API key setup and collection
options.

## Layout

- `index.qmd` and `_quarto.yml`: site content and configuration
- `scripts/`: supplemental exploratory R analyses
- `data/`: source and derived datasets
- `notebooks/`: exploratory notebook
- `docs/`: project reference PDFs
