# Orthotile

[![CI](https://github.com/abhiTronix/Orthotile/actions/workflows/ci.yml/badge.svg)](https://github.com/abhiTronix/Orthotile/actions/workflows/ci.yml)
[![PyPI version](https://img.shields.io/pypi/v/orthotile.svg)](https://pypi.org/project/orthotile/)
[![Python versions](https://img.shields.io/pypi/pyversions/orthotile.svg)](https://pypi.org/project/orthotile/)
[![License](https://img.shields.io/pypi/l/orthotile.svg)](https://github.com/abhiTronix/Orthotile/blob/main/LICENSE)

A Python library for splitting high-res Orthomosaic TIFF images into tiles for Computer Vision tasks, and stitching them back.

## Installation

```sh
python -m pip install orthotile
```

Requires Python 3.12 or newer. You don't need to install GDAL, it comes with the [rasterio](https://rasterio.readthedocs.io) wheels on:

| Platform | Architectures | Requires |
|---|---|---|
| Linux | x86_64, aarch64 | glibc 2.28 or newer (Debian 10+, Ubuntu 20.04+, RHEL 8+) |
| macOS | arm64, x86_64 | macOS 15 or newer |
| Windows | amd64, arm64 | |

On minimal Linux images such as `python:3.14-slim`, `import orthotile` fails with `libexpat.so.1: cannot open shared object file`. Install that library first: `apt-get update && apt-get install -y libexpat1`.

There are no rasterio wheels for Alpine and other musl-based Linux distributions. There you need to [build rasterio](https://rasterio.readthedocs.io/en/stable/installation.html) against your own GDAL.

## Usage

### 1. Generate tiles from an orthomosaic TIFF image

```python
import orthotile

# initialize Tiler class with an 8-bit RGB or RGBA TIFF image and the output folder path
tiler = orthotile.Tiler(orthomosaic_image_path="orthomosaic_image.tiff", output_folderpath="tiles")

# generate tiles of given dimension
tiler.generate_tiles(tile_dimensions=512)
```

Tiles are saved as `rgba_{row}_{column}.tiff`, where `row` and `column` are the position of the tile's top-left pixel in the orthomosaic.

- **Edges:** If the image size isn't a multiple of `tile_dimensions`, `pad_edges` decides what happens to the right and bottom edges:

  | `pad_edges` | Edge tiles | Stitched image |
  |---|---|---|
  | `True` (default) | Filled up with transparent pixels | Complete |
  | `False` | Left out, with a warning | Transparent at the right and bottom edges |

- **Blank tiles:** Fully white tiles are skipped. They are transparent in the stitched image.
- **Fourth band:** It is always read as alpha (transparency).
- **Output folder:** It is created if missing. If it already has tiles, `generate_tiles()` raises a `FileExistsError` and leaves them as they are.

### 2. Stitch tiles back to an orthomosaic image

```python
import orthotile

# initialize Stitcher class with tiles folder path,
# size of the original orthomosaic image and tile dimension/size
stitcher = orthotile.Stitcher(
    tiles_folder_path="tiles",
    orthomosaic_channel_width=57588,
    orthomosaic_channel_height=47222,
    tiles_size=512,
)

# stitch tiles back to orthomosaic image and cleanup tiles
stitcher.stitch(cleanup_tiles=True)
```

The image is saved in the tiles folder as `{timestamp}_rgba.png`. Use `stitch(extension=".tiff")` for another format, it must support transparency.

> [!NOTE]
> The whole stitched image is held in memory, at 4 bytes per pixel. The 57588x47222 image above needs about 11 GB.

### 3. Generate tiles and stitch them back

```python
import orthotile

tiler = orthotile.Tiler(orthomosaic_image_path="orthomosaic_image.tiff", output_folderpath="tiles")
tiler.generate_tiles(tile_dimensions=512)

# initialize Stitcher class with metadata from Tiler class directly
stitcher = orthotile.Stitcher(**tiler.get_metadata)
stitcher.stitch(cleanup_tiles=True)
```

## Development

With [Poetry](https://python-poetry.org) 2.2 or newer:

```sh
git clone https://github.com/abhiTronix/Orthotile.git
cd Orthotile
poetry install

# run tests
poetry run pytest

# lint and format
poetry run ruff check .
poetry run ruff format .
```

Or with pip 25.1 or newer, in a virtual environment: `python -m pip install -e . --group dev`.

To release, raise `version` in `pyproject.toml` and publish a GitHub release with the tag `orthotile-<version>`. The package is then tested, built and published to PyPI automatically, and the same wheel and `.tar.gz` are attached to the release.

## License

Copyright (c) 2023 [Abhishek Thakur (@abhiTronix)](https://github.com/abhiTronix). Released under the [Apache 2.0 License](https://github.com/abhiTronix/Orthotile/blob/main/LICENSE).
