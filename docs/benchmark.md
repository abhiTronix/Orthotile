---
title: Orthotile vs SAHI
tags:
  - benchmark
---

# Orthotile vs SAHI

On a 20000x20000 pixel GeoTIFF, Orthotile needs **983 MB** of memory where [SAHI](https://github.com/obss/sahi) needs **2599 MB**. With a smaller GDAL cache it needs **176 MB**. SAHI is about twice as fast.

SAHI is a popular library for running detection models on large images. It slices an image, runs the model on the slices, and merges the detections. Both libraries cut images into tiles, so that is what we compare.

## Cut a GeoTIFF into tiles

512x512 TIFF tiles, with `Tiler.generate_tiles()` and `sahi.slicing.slice_image()`:

| Image | Overlap | Memory: Orthotile | Memory: SAHI | Time: Orthotile | Time: SAHI |
|---|---|---|---|---|---|
| 10000x10000 | 0 | **440 MB** | 754 MB | 1.0 s | **0.6 s** |
| 10000x10000 | 64 px | **437 MB** | 754 MB | 1.3 s | **0.7 s** |
| 20000x20000 | 0 | **983 MB** | 2599 MB | 4.3 s | **2.3 s** |
| 20000x20000 | 64 px | **985 MB** | 2599 MB | 5.4 s | **2.4 s** |

SAHI loads the whole image, so its memory grows with it. Orthotile reads the image in parts. Most of its memory is GDAL's cache, which stops growing at 5% of RAM by default. With `GDAL_CACHEMAX=64`:

| Image | Overlap | Memory: Orthotile | Memory: SAHI | Time: Orthotile | Time: SAHI |
|---|---|---|---|---|---|
| 20000x20000 | 0 | **176 MB** | 2599 MB | 4.2 s | **2.2 s** |
| 20000x20000 | 64 px | **176 MB** | 2599 MB | 5.6 s | **2.6 s** |

## Stitch the tiles

SAHI returns boxes and polygons, and has no function to stitch tiles, so there is nothing to compare with. The time includes the check of the saved file.

| Image | Overlap | Memory | Time |
|---|---|---|---|
| 10000x10000 | 0 | 538 MB | 2.3 s |
| 10000x10000 | 64 px | 568 MB | 2.7 s |
| 20000x20000 | 0 | 967 MB | 9.9 s |
| 20000x20000 | 64 px | 1011 MB | 11.5 s |

## Features

| | Orthotile 0.4.0 | SAHI 0.20.3 |
|---|---|---|
| Keeps CRS and transform | ✅ | ❌ |
| Reads the image in parts | ✅ | ❌ Loads all of it |
| Stitches tiles or masks into one raster | ✅ | ❌ Returns boxes and polygons |
| Keeps transparency and nodata | ✅ | ❌ |
| Skips blank tiles | ✅ | ❌ Only slices without annotations, for COCO datasets |
| Overlapping tiles | ✅ | ✅ |
| Runs the model and merges duplicate detections | ❌ | ✅ |
| COCO tools and command line | ❌ | ✅ |

## Which one to use

**Use SAHI** to detect objects in images that fit in memory. It runs the model for you and merges duplicate boxes.

**Use Orthotile** when the image is too big for that, when you need a full-size mask, or when the result has to line up with a map.

## How we measured

- Medians of 3 runs, each in its own process, on Linux (WSL2) with 16 GB of RAM and Python 3.14, January 2027. Orthotile 0.4.0, SAHI 0.20.3, rasterio 1.5.2.
- The image is an RGB GeoTIFF with random pixels, which can't be compressed. File sizes of real images are smaller.
- Orthotile's tiles have a fourth band for transparency, so it writes a third more data than SAHI.

To run it yourself on Linux or macOS:

```sh
git clone https://github.com/abhiTronix/Orthotile.git
cd Orthotile
python -m pip install . sahi
python scripts/benchmark.py 10000 20000
GDAL_CACHEMAX=64 python scripts/benchmark.py 20000
```

It makes its own test images and deletes them afterwards.
