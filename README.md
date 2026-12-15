# Book and Movie Ratings

Quarto website source for the STAT 386 final project. The site is configured for GitHub Pages deployment through GitHub Actions.

## Render locally

Install [Quarto](https://quarto.org/docs/get-started/), then from the repository root run:

```sh
python -m pip install -r requirements-report.txt
python -m ipykernel install --user --name bookmovie --display-name "Python (bookmovie report)"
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

The package workflows read and write CSV files under `data/`. Use
`uv run --project bookmovie bookmovie` to collect data and
`uv run --project bookmovie bookmovie-clean-data` to create the analysis cohort.
The local data files are ignored by Git; collect them again in a fresh checkout.

## Layout

- `index.qmd` and `_quarto.yml`: site content and configuration
- `scripts/`: optional exploratory R analyses
- `data/`: source and derived datasets
- `notebooks/`: exploratory notebook
- `docs/`: project reference PDFs
