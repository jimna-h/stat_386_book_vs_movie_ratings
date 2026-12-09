# Book and Movie Ratings

Quarto website source for the STAT 386 final project. The site is configured for GitHub Pages deployment through GitHub Actions.

## Render locally

Install [Quarto](https://quarto.org/docs/get-started/) and R, then from the repository root run:

```sh
quarto render
```

The generated site is written to `_site/`. To preview it locally, run `quarto preview`.

The R analysis reads and writes CSV files under `data/`; run the cleaning script from the repository root with `Rscript scripts/clean_data.R` before rendering if you want to regenerate the cleaned dataset.

## Layout

- `index.qmd` and `_quarto.yml`: site content and configuration
- `scripts/`: data cleaning and analysis scripts
- `data/`: source and derived datasets
- `notebooks/`: exploratory notebook
- `docs/`: project reference PDFs
