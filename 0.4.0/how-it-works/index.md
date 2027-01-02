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
| `overlap` | 64 for 512 px tiles | Raise it if the seams are visible or your objects are larger. It can be up to half the tile size. |

More overlap means more tiles. 64 px at tile size 512 gives about 30% more, and your model has to process all of them.

## When to use it

Orthotile is a good fit if:

- the image doesn't fit in memory,
- you need a full-size segmentation mask, or any other raster,
- the result has to line up with a map.

You may not need it if:

- you want to detect objects in images that fit in memory. [SAHI](<https://github.com/obss/sahi>) runs the model for you and merges duplicate boxes.
- your model can read the whole image at once.
- your image has more than 4 bands or isn't 8-bit. Orthotile only reads 8-bit RGB and RGBA for now. Masks can have any number of bands and any data type.
