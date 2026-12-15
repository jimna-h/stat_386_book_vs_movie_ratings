# Book and Movie Ratings

Quarto website source for the STAT 386 final project. The site is configured for GitHub Pages deployment through GitHub Actions.

## Render locally

Install [Quarto](https://quarto.org/docs/get-started/), Python 3.12, and R. The report uses Python code cells and the tutorial uses R; install the report dependencies and render from the repository root:

```sh
python -m pip install -r requirements-report.txt
python -m ipykernel install --user --name bookmovie --display-name "Python (bookmovie report)"
quarto render
```

The generated site is written to `_site/`. To preview it locally, run `quarto preview`.

## Run the Streamlit app

The published app is available at <https://filmadaptation.streamlit.io>.

From the repository root, run:

```sh
uv run --project bookmovie streamlit run app/streamlit_app.py
```

The app includes an interactive ratings explorer, a cross-validated rating
predictor, and a nearest-adaptation finder. Streamlit and model dependencies
are declared in `bookmovie/pyproject.toml`; `app/requirements.txt` is used when
deploying the app from Streamlit Community Cloud.

The analysis workflows read and write CSV files under `data/`. The current
cleaning entry point is `uv run --project bookmovie bookmovie-clean-data`;
`Rscript scripts/clean_data.R` remains available for the R workflow.

## Layout

- `index.qmd` and `_quarto.yml`: site content and configuration
- `scripts/`: data cleaning and analysis scripts
- `data/`: source and derived datasets
- `notebooks/`: exploratory notebook
- `docs/`: project reference PDFs
