![Orthotile. Tile it. Run any model. Get a map back. An aerial photo of farm fields breaks up into square tiles, and some of them have turned into masks.](<https://abhitronix.github.io/Orthotile/latest/assets/banner.webp>)

# Your orthomosaic is 50,000 pixels wide. Your model takes 512.

Orthotile cuts orthomosaics that don't fit in memory into georeferenced tiles, and stitches the output of any model back into one GeoTIFF that lines up with the original.

```
python -m pip install orthotile
```

[Quick start](<https://abhitronix.github.io/Orthotile/latest/quick-start/index.md>) [Orthotile vs SAHI](<https://abhitronix.github.io/Orthotile/latest/benchmark/index.md>)

![Animation: an aerial photo of farm fields splits into 15 overlapping tiles. Each tile turns into a mask of its green plants. The masks join into one image with the same map coordinates as the photo, and line up with its fields.](<https://abhitronix.github.io/Orthotile/latest/assets/demo.webp>)

Made with Orthotile and the [quick start](<https://abhitronix.github.io/Orthotile/latest/quick-start/index.md>). The "model" is a colour threshold that finds green plants. [Image credits](<https://abhitronix.github.io/Orthotile/latest/contributing/index.md#image-credits>)

## In a few lines

```
import orthotile

tiler = orthotile.Tiler("orthomosaic.tif", "tiles")
tiler.generate_tiles(tile_dimensions=512, overlap=64)

for path in tiler.out.glob("rgba_*.tiff"):
    ...  # run your model and save its mask over the tile

stitcher = orthotile.Stitcher(**tiler.get_metadata)
stitcher.stitch()  # one GeoTIFF with the CRS of the orthomosaic
```

## Where to go next

- **[Quick start](<https://abhitronix.github.io/Orthotile/latest/quick-start/index.md>)**

  From a sample image to a mask you can open in QGIS, in one script.
- **[How it works](<https://abhitronix.github.io/Orthotile/latest/how-it-works/index.md>)**

  What happens to your pixels, and how to choose tile size and overlap.
- **[Use your model](<https://abhitronix.github.io/Orthotile/latest/models/index.md>)**

  Segmentation masks, and detections as map coordinates or GeoJSON.
- **[Benchmark](<https://abhitronix.github.io/Orthotile/latest/benchmark/index.md>)**

  Memory and time compared with SAHI, and when SAHI is the better choice.
