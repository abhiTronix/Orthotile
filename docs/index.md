---
title: Orthotile
hide:
  - navigation
  - toc
---

<div class="ot-hero" markdown>

<img class="ot-banner" src="assets/banner.webp" alt="Orthotile. Tile it. Run any model. Get a map back. An aerial photo of farm fields breaks up into square tiles, and some of them have turned into masks." width="1280" height="400">

# Your orthomosaic is 50,000 pixels wide. Your model takes 512.

<p class="ot-lead">Orthotile cuts orthomosaics that don't fit in memory into georeferenced tiles, and stitches the output of any model back into one GeoTIFF that lines up with the original.</p>

```sh
python -m pip install orthotile
```

[Quick start](quick-start.md){ .md-button .md-button--primary }
[Orthotile vs SAHI](benchmark.md){ .md-button }

</div>

<picture>
  <source media="(prefers-reduced-motion: reduce)" srcset="assets/demo-still.webp">
  <img class="ot-demo" src="assets/demo.webp" alt="Animation: an aerial photo of farm fields splits into 15 overlapping tiles. Each tile turns into a mask of its green plants. The masks join into one image with the same map coordinates as the photo, and line up with its fields." width="800" height="560" loading="lazy">
</picture>

<p class="ot-caption" markdown><small>Made with Orthotile and the [quick start](quick-start.md). The "model" is a colour threshold that finds green plants. [Image credits](contributing.md#image-credits)</small></p>

## In a few lines

```python
import orthotile

tiler = orthotile.Tiler("orthomosaic.tif", "tiles")
tiler.generate_tiles(tile_dimensions=512, overlap=64)

for path in tiler.out.glob("rgba_*.tiff"):
    ...  # run your model and save its mask over the tile

stitcher = orthotile.Stitcher(**tiler.get_metadata)
stitcher.stitch()  # one GeoTIFF with the CRS of the orthomosaic
```

## Where to go next

<div class="grid cards ot-two" markdown>

-   :lucide-rocket:{ .lg .middle } **[Quick start](quick-start.md)**

    From a sample image to a mask you can open in QGIS, in one script.

-   :lucide-grid-3x3:{ .lg .middle } **[How it works](how-it-works.md)**

    What happens to your pixels, and how to choose tile size and overlap.

-   :lucide-brain-circuit:{ .lg .middle } **[Use your model](models.md)**

    Segmentation masks, and detections as map coordinates or GeoJSON.

-   :lucide-gauge:{ .lg .middle } **[Benchmark](benchmark.md)**

    Memory and time compared with SAHI, and when SAHI is the better choice.

</div>
