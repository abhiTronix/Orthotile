# Contributing

Found a bug or have an idea? [Open an issue](https://github.com/abhiTronix/Orthotile/issues/new/choose). For larger changes, please do that before you write code.

## Set up

=== "pip (25.1 or newer)"

    ```sh
    git clone https://github.com/abhiTronix/Orthotile.git
    cd Orthotile
    python -m pip install -e . --group dev
    ```

    Use a virtual environment.

=== "Poetry (2.2 or newer)"

    ```sh
    git clone https://github.com/abhiTronix/Orthotile.git
    cd Orthotile
    poetry install
    ```

## Tests and lint

```sh
pytest
ruff check .
ruff format .
```

With Poetry, put `poetry run` before each command.

## Docs

The site is built with [Zensical](https://zensical.org) from `docs/` and `zensical.toml`. This shows a preview at `http://localhost:8000`:

```sh
python -m pip install --group docs
zensical serve
```

A push to `main` updates the `latest` version of the site, and a release adds one with its number.

## Release

Raise `version` in `pyproject.toml` and publish a GitHub release with the tag `orthotile-<version>`. The package is then tested, built and published to PyPI automatically, and the same wheel and `.tar.gz` are attached to the release.

## Image credits

The aerial photos in the banner, logo, demo and sample image come from the National Agriculture Imagery Program (NAIP) of the USDA Farm Service Agency. They show fields near Ulysses, Kansas, in May and July 2023, scaled from 0.3 m to 2 m per pixel. NAIP photos are in the public domain.
