# Cut an image into tiles

```
import orthotile

tiler = orthotile.Tiler("orthomosaic.tif", "tiles")
tiler.generate_tiles(tile_dimensions=512, overlap=64)
```

The image has to be an 8-bit RGB or RGBA TIFF.

## Files

Tiles are saved as `rgba_{row}_{column}.tiff`, where `row` and `column` are the position of the tile's top-left pixel in the orthomosaic. They always have four bands: red, green, blue and alpha. Each tile has the CRS of the orthomosaic and its own transform, so it opens at the right place in QGIS.

Tiles are not compressed. A 512x512 tile takes about 1 MB.

The output folder is created if it is missing. If it already has tiles, `generate_tiles()` raises a `FileExistsError` and leaves them as they are.

## Overlap

`overlap` is the number of pixels that neighbouring tiles share, from 0 (the default) to half of `tile_dimensions`. [How it works](<https://abhitronix.github.io/Orthotile/latest/how-it-works/index.md#overlap>) explains what it is for and which value to start with.

## Edges

Tiles rarely fit the image exactly. `pad_edges` decides what happens at the right and bottom edges:

| `pad_edges` | Edge tiles | Stitched image |
| --- | --- | --- |
| `True` (default) | Filled up with transparent pixels | Complete |
| `False` | Left out, with a warning | Transparent at the right and bottom edges |

## Blank tiles and transparency

- Tiles that are fully white, transparent or nodata are skipped. They are transparent in the stitched image, and 0 in a stitched mask.
- A fourth band is always read as alpha.
- In RGB images, nodata pixels become transparent.

## Memory

Most of the memory goes to GDAL's cache, which takes up to 5% of your RAM by default. Limit it with an environment variable, in megabytes:

```
GDAL_CACHEMAX=64 python my_script.py
```

In the [benchmark](<https://abhitronix.github.io/Orthotile/latest/benchmark/index.md>), this takes a 20000x20000 image from 983 MB to 176 MB, without making tiling slower. Before you do it for stitching, read [how large the cache should be](<https://abhitronix.github.io/Orthotile/latest/stitching/index.md#memory-and-file-size>).
