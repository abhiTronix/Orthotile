# How it works

An orthomosaic is one aerial image made from hundreds of drone or plane photos, with map coordinates for each pixel. It is often tens of thousands of pixels wide. Models take a few hundred. Scaling the image down would lose the small things you are looking for, so it has to be cut up, and the results have to end up at the right place again.

## The three steps

1. **Tile.** [`Tiler`](<https://abhitronix.github.io/Orthotile/latest/tiling/index.md>) reads the image one tile at a time and saves each one as a small GeoTIFF with its own map position. Blank tiles are skipped.
2. **Run your model.** Use any framework. Read a tile, save the mask over it. Orthotile isn't involved, so you can do this on another machine or in parallel.
3. **Stitch.** [`Stitcher`](<https://abhitronix.github.io/Orthotile/latest/stitching/index.md>) writes the masks into one GeoTIFF, again one tile at a time. It has the size, CRS and transform of the original.

Neither tiling nor stitching holds the whole image in memory. [The benchmark](<https://abhitronix.github.io/Orthotile/latest/benchmark/index.md>) has the numbers.

## Overlap

Without overlap, a tree on a tile border is cut in two, and models are least accurate near the border, where they can't see what comes next. With `overlap=64`, neighbouring tiles share 64 pixels, so most objects are complete on at least one tile.

![Two overlapping tiles. Each one keeps its own half of the shared strip.](<https://abhitronix.github.io/Orthotile/latest/assets/overlap.svg>)

When stitching, each tile gives up half the overlap on every side that faces another tile. Each pixel then comes from exactly one tile, the one where it is further from the border. Values are never averaged, so class masks stay class masks.

## Choose tile size and overlap

| Setting | Start with | Then |
| --- | --- | --- |
| `tile_dimensions` | The size your model was trained on, often 512 | Keep the scale of the training images too. A model trained on 5 cm pixels does badly on 30 cm pixels at any tile size. |
| `overlap` | 64 for 512 px tiles | Raise it if the seams are visible or your objects are larger. It can be up to half the tile size. For convolutional models you can [work it out](<#overlap-for-convolutional-models>). |

More overlap means more tiles. 64 px at tile size 512 gives about 30% more, and your model has to process all of them.

### Overlap for convolutional models

A convolutional model only looks at pixels within a certain distance, the radius of its receptive field. If every pixel in the stitched image has that much context in its tile, the seams are gone: the result is the same as running the model on the whole image at once.

1. **Overlap:** twice the radius, because each tile gives up half the overlap per side. A classic U-Net needs 92 pixels per side.
2. **Stride:** `tile_dimensions - overlap` has to be a multiple of the model's stride, the factor by which it shrinks the image. For a U-Net with 4 poolings that is 16, so round 92 up to 96 and use `overlap=192`.

We tried this on a small network with the layout of a U-Net, with 512 px tiles:

| `overlap` | 512 - `overlap` is a multiple of 16 | Pixels to process | Largest error |
| --- | --- | --- | --- |
| 64 | Yes | 1.3x | 0.06 |
| 160 | Yes | 2.1x | 0.00003 |
| 192 | Yes | 2.6x | None, only rounding |
| 200 | No | 2.7x | 0.0004 |

The error is relative to the average output. The weights were random, so the errors of your model will be different.

Larger tiles make overlap cheaper: 192 pixels at tile size 1024 is 1.5x instead of 2.6x. And you may not need all of it, because pixels far away often matter little. [Test for seams](<https://abhitronix.github.io/Orthotile/latest/models/index.md#test-for-seams>) shows how to find the smallest overlap that is good enough.

Overlap can't remove every difference if the model uses the whole tile at once, for example with global attention, or normalization computed on each tile.

## When to use it

Orthotile is a good fit if:

- the image doesn't fit in memory,
- you need a full-size segmentation mask, or any other raster,
- the result has to line up with a map.

You may not need it if:

- you want to detect objects in images that fit in memory. [SAHI](<https://github.com/obss/sahi>) runs the model for you and merges duplicate boxes.
- your model can read the whole image at once.
- your image has more than 4 bands or isn't 8-bit. Orthotile only reads 8-bit RGB and RGBA for now. Masks can have any number of bands and any data type.
