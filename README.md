# Snaketriage

[Snakemake](https://github.com/snakemake/) is a powerful and versatile workflow manager for all kinds of data processing tasks.
However, over the past years a considerable backlog of open but potentially outdated, duplicated, or highly connected issues have accumulated.

The purpose of this project is to implement a triage workflow that watches the [public Snakemake issues](https://github.com/snakemake/snakemake/issues), groups issues by topic, and ranks the resulting clusters by relevance.

The goal is also to flag issues/meta-issues that are potentially outdated and superseded by the current code-base, and suggest those for closing or quick fixes.

## Current scope

The tool can be run locally or as a Github action.
Briefly, it consists of the following steps:

1. Fetch open issues from the Snakemake GitHub repository using [PyGithub](https://github.com/PyGithub/PyGithub).
2. Embed issue text using a sentence-transformer model.
3. Cluster issues by similarity into meta-issues, identify overarching topics using [KeyBERT](https://github.com/MaartenGr/KeyBERT)
4. Post-processing: Rank meta-issues by relevance (code impact, criticality, age); *in progress*
5. Render results as a static web page, served on [GitHub.io](https://mpusp.github.io/snaketriage)

## Project layout

- `src/snaketriage/cli.py` — Main entrypoint for `snaketriage`
- `src/snaketriage/github_client.py` — Fetches open issues from GitHub
- `src/snaketriage/embedding.py` — Creates text embeddings for downloaded issues
- `src/snaketriage/clustering.py` — Clusters issue embeddings and generates visualizations
- `data/raw/` — raw issue dumps
- `data/models/` — downloaded sentence-transformer models
- `data/embeddings/` — serialized embeddings and metadata
- `data/clusters/` — generated output, including cluster figures and tables
- `page/` — static page source files
- `build/` — generated static site output (not committed)
- `.github/workflows` — GitHub Actions workflow files

## Setup

This project is managed by [pixi](https://pixi.prefix.dev/) for dependency management and tasks.
The tool can be run and tested using pixi tasks, it can be installed via PyPi, or in the most usual case, run via GitHub Actions which will render and deploy a static website (planned, not yet implemented).

### GitHub

```bash
# fetch latest version of the repository from GitHub
git clone https://github.com/MPUSP/snaketriage.git
cd snaketriage

# create and activate virtual environment for pixi
pixi install
pixi shell

# run dedicated tasks
pixi run test-small-repo
```

### PyPi

- TODO: Installation instructions for PyPi to be added once it is released

## Unit tests

Test fetching and embedding issues using `pytest`:

```bash
pixi run pytest-github-client
pixi run pytest-embed
pixi run pytest-cluster
```

## Formatting and linting

Code formatting and linting is performed using Ruff:

```bash
pixi run ruff check .
pixi run ruff format .
```

## Environment

For authenticated reads against the GitHub API (higher rate limit), export your GitHub token as an environment variable:

```bash
export GITHUB_TOKEN=<your_token_here>
```

## Authors

- Dr. Michael Jahn
  - Affiliation: [Max-Planck-Unit for the Science of Pathogens](https://www.mpusp.mpg.de/) (MPUSP), Berlin, Germany
  - ORCID profile: https://orcid.org/0000-0002-3913-153X
  - github page: https://github.com/m-jahn
- AI contributions
  - Copilot was used for planning as well as drafting boilerplate code
  - all code was thoroughly reviewed and tested by the author

## License

This project is licensed under the MIT License. See the [LICENSE](LICENSE) file for details.
