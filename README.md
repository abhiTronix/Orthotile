<p align="center">
  <img src="https://raw.githubusercontent.com/abhiTronix/Orthotile/main/docs/assets/banner.webp" alt="Orthotile. Tile it. Run any model. Get a map back. An aerial photo of farm fields breaks up into square tiles, and some of them have turned into masks." width="100%">
</p>

<p align="center">
  <a href="https://abhitronix.github.io/Orthotile/"><b>Documentation</b></a> &nbsp;•&nbsp;
  <a href="https://abhitronix.github.io/Orthotile/latest/quick-start/"><b>Quick start</b></a> &nbsp;•&nbsp;
  <a href="https://abhitronix.github.io/Orthotile/latest/benchmark/"><b>Benchmark</b></a> &nbsp;•&nbsp;
  <a href="https://github.com/abhiTronix/Orthotile/releases"><b>Releases</b></a>
</p>

<p align="center">
  <a href="https://github.com/abhiTronix/Orthotile/actions/workflows/ci.yml"><img src="https://github.com/abhiTronix/Orthotile/actions/workflows/ci.yml/badge.svg" alt="CI status"></a>
  <a href="https://pypi.org/project/orthotile/"><img src="https://img.shields.io/pypi/v/orthotile.svg" alt="PyPI version"></a>
  <a href="https://pypi.org/project/orthotile/"><img src="https://img.shields.io/pypi/pyversions/orthotile.svg" alt="Python versions"></a>
  <a href="https://github.com/abhiTronix/Orthotile/blob/main/LICENSE"><img src="https://img.shields.io/pypi/l/orthotile.svg" alt="License"></a>
</p>

&nbsp;

Orthotile cuts orthomosaics that don't fit in memory into georeferenced tiles, and stitches the output of **any model** back into one GeoTIFF that lines up with the original.

<p align="center">
  <img src="https://raw.githubusercontent.com/abhiTronix/Orthotile/main/docs/assets/demo.webp" alt="Animation: an aerial photo of farm fields splits into 15 overlapping tiles. Each tile turns into a mask of its green plants. The masks join into one image with the same map coordinates as the photo, and line up with its fields." width="800">
</p>

<p align="center"><sub>Made with the quick start below. The "model" is a colour threshold that finds green plants.</sub></p>

&nbsp;

## Why not SAHI?

[SAHI](https://github.com/obss/sahi) is great at finding objects in images that fit in memory. Orthotile is better when the image is too big for that, when you need a full-size mask, or when the result has to be on a map.

| | Orthotile | SAHI |
|---|---|---|
| Memory to tile a 20000x20000 image | **983 MB**, or **176 MB** with a smaller cache | 2599 MB |
| Time for the same image | 4.3 s | **2.3 s** |
| Keeps the map position (CRS and transform) | ✅ | ❌ |
| Stitches masks into one raster | ✅ | ❌ |
| Keeps transparency, skips blank tiles | ✅ | ❌ |
| Overlapping tiles | ✅ | ✅ |
| Runs the model and merges duplicate boxes | ❌ | ✅ |

[How we measured, and all numbers](https://abhitronix.github.io/Orthotile/latest/benchmark/)

> [!TIP]
> Only need boxes, and the image fits in memory? Use SAHI.

&nbsp;

## Install

```sh
python -m pip install orthotile
```

> [!NOTE]
> Requires Python 3.12 or newer. You don't need to install GDAL. [Platforms and troubleshooting](https://abhitronix.github.io/Orthotile/latest/install/)

&nbsp;

## Quick start

This runs as it is, with a [sample image](https://github.com/abhiTronix/Orthotile/raw/main/docs/assets/fields.tif) of farm fields in Kansas:

```python
from urllib.request import urlretrieve

import orthotile
import rasterio

urlretrieve("https://github.com/abhiTronix/Orthotile/raw/main/docs/assets/fields.tif", "fields.tif")

# cut the image into tiles
tiler = orthotile.Tiler("fields.tif", "tiles")
tiler.generate_tiles(tile_dimensions=512, overlap=64)

# replace each tile with a mask
for path in tiler.out.glob("rgba_*.tiff"):
    with rasterio.open(path) as tile:
        red, green, blue, alpha = tile.read()
        profile = tile.profile
    mask = green > 1.2 * red  # your model goes here
    profile.update(count=1)
    with rasterio.open(path, "w", **profile) as file:
        file.write(mask.astype("uint8") * 255, 1)

# stitch the masks back into one GeoTIFF
stitcher = orthotile.Stitcher(**tiler.get_metadata)
print(stitcher.stitch(cleanup_tiles=True))
```

Open the mask in [QGIS](https://qgis.org) together with `fields.tif`: it lies exactly over the fields.

&nbsp;

## Learn more

- [How it works](https://abhitronix.github.io/Orthotile/latest/how-it-works/), and how to choose tile size and overlap
- [Tiling](https://abhitronix.github.io/Orthotile/latest/tiling/): edges, blank tiles, transparency, memory
- [Stitching](https://abhitronix.github.io/Orthotile/latest/stitching/): the saved file, and deleting tiles safely
- [Use your model](https://abhitronix.github.io/Orthotile/latest/models/): masks, map coordinates, GeoJSON
- [API](https://abhitronix.github.io/Orthotile/latest/api/)

&nbsp;

## Contributing

Bug reports and ideas are welcome in the [issues](https://github.com/abhiTronix/Orthotile/issues). To work on the code, see [Contributing](https://abhitronix.github.io/Orthotile/latest/contributing/).

## License

Copyright (c) 2023 [Abhishek Thakur (@abhiTronix)](https://github.com/abhiTronix). Released under the [Apache 2.0 License](https://github.com/abhiTronix/Orthotile/blob/main/LICENSE).

Aerial photos: USDA National Agriculture Imagery Program (NAIP), 2023, public domain.
