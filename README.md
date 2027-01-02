# Orthotile

[![CI](https://github.com/abhiTronix/Orthotile/actions/workflows/ci.yml/badge.svg)](https://github.com/abhiTronix/Orthotile/actions/workflows/ci.yml)
[![PyPI version](https://img.shields.io/pypi/v/orthotile.svg)](https://pypi.org/project/orthotile/)
[![Python versions](https://img.shields.io/pypi/pyversions/orthotile.svg)](https://pypi.org/project/orthotile/)
[![License](https://img.shields.io/pypi/l/orthotile.svg)](https://github.com/abhiTronix/Orthotile/blob/main/LICENSE)

A Python library for splitting high-res Orthomosaic TIFF images into tiles for Computer Vision tasks, and stitching them back. Tiles, stitched images and masks keep their georeferencing (CRS and transform), and the image never has to fit in memory.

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

Tiles are saved as `rgba_{row}_{column}.tiff`, where `row` and `column` are the position of the tile's top-left pixel in the orthomosaic. Each tile has the CRS of the orthomosaic and its own transform, so it opens at the right place in QGIS.

- **Edges:** If the image size isn't a multiple of `tile_dimensions`, `pad_edges` decides what happens to the right and bottom edges:

  | `pad_edges` | Edge tiles | Stitched image |
  |---|---|---|
  | `True` (default) | Filled up with transparent pixels | Complete |
  | `False` | Left out, with a warning | Transparent at the right and bottom edges |

- **Blank tiles:** Tiles that are fully white, transparent or nodata are skipped. They are transparent in the stitched image.
- **Transparency:** A fourth band is always read as alpha. In RGB images, nodata pixels become transparent.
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
image_path = stitcher.stitch(cleanup_tiles=True)
```

The image is saved in the tiles folder as `{timestamp}_stitched.tiff`, a compressed GeoTIFF with the CRS and transform of the tiles. It is compared with the tiles before they are deleted.

### 3. Run a model on the tiles and stitch its masks

Save each mask over its tile, with the same name and size. The stitched mask has the same bands and data type as your masks, and the georeferencing of the orthomosaic.

```python
import orthotile
import rasterio

tiler = orthotile.Tiler(orthomosaic_image_path="orthomosaic_image.tiff", output_folderpath="tiles")
tiler.generate_tiles(tile_dimensions=512)

for path in tiler.out.glob("rgba_*.tiff"):
    with rasterio.open(path) as tile:
        pixels = tile.read([1, 2, 3])
    mask = model(pixels)  # your model, returns a (512, 512) uint8 array
    with rasterio.open(
        path, "w", driver="GTiff", width=512, height=512, count=1, dtype="uint8"
    ) as file:
        file.write(mask, 1)

# initialize Stitcher class with metadata from Tiler class directly
stitcher = orthotile.Stitcher(**tiler.get_metadata)
mask_path = stitcher.stitch(cleanup_tiles=True)
```

Skipped blank tiles are 0 in the stitched mask.

### 4. Convert detections to map coordinates

Use the transform of the tile, before you save anything over it:

```python
import rasterio

with rasterio.open("tiles/rgba_512_1024.tiff") as tile:
    left, top = tile.xy(y_min, x_min, offset="ul")
    right, bottom = tile.xy(y_max, x_max, offset="ul")
    crs = tile.crs
```

## Orthotile vs SAHI

[SAHI](https://github.com/obss/sahi) is a popular library for running detection models on large images. It slices an image, runs the model on the slices and merges the detections. Orthotile is made for orthomosaics: georeferenced tiles on disk, any model in between, and a georeferenced raster back.

| | Orthotile 0.3.0 | SAHI 0.20.3 |
|---|---|---|
| Keeps CRS and transform | ✅ | ❌ |
| Reads the image in parts | ✅ | ❌ Loads all of it |
| Stitches tiles or masks into one raster | ✅ | ❌ Returns detections as boxes and polygons |
| Keeps transparency and nodata | ✅ | ❌ |
| Skips blank tiles | ✅ | ❌ Only slices without annotations, for COCO datasets |
| Overlapping tiles | ❌ Planned for 0.4.0 | ✅ |
| Runs the model and merges duplicate detections | ❌ | ✅ |
| COCO tools and command line | ❌ | ✅ |

Cutting an RGB GeoTIFF into 512x512 TIFF tiles without overlap, with `Tiler.generate_tiles()` and `sahi.slicing.slice_image()`:

| Image | Peak memory: Orthotile | Peak memory: SAHI | Time: Orthotile | Time: SAHI |
|---|---|---|---|---|
| 10000x10000 | **422 MB** | 723 MB | 1.0 s | **0.6 s** |
| 20000x20000 | **940 MB** | 2482 MB | 4.5 s | **2.5 s** |

SAHI is faster, but its memory grows with the image. Orthotile's levels off, because most of it is GDAL's cache, which is limited to 5% of RAM by default. Set the `GDAL_CACHEMAX=64` environment variable to lower it: the 20000x20000 image then needs 168 MB and 9.6 s. Stitching that image back took 926 MB and 13.4 s, including the check of the saved file.

Median of 3 runs on Linux (WSL2) with 16 GB of RAM and Python 3.14, January 2027. The `GDAL_CACHEMAX=64` numbers are from one run.

**Use SAHI** to detect objects in images that fit in memory. **Use Orthotile** for orthomosaics that don't, for segmentation masks, or when the result has to line up with a map.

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
