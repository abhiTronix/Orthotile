# Use your model

Orthotile doesn't run models, so any framework works. Every tile is a file: read it, run the model, and save the result.

## Check the pixel size

Models work best at the scale they were trained on. A car that is 40 pixels long at 10 cm per pixel is only 8 pixels long at 50 cm. Orthotile doesn't check or change the scale, so look at it before you cut the image:

```
import rasterio

with rasterio.open("orthomosaic.tif") as image:
    print(image.res, image.crs.linear_units)  # (0.1, 0.1) metre
```

All tiles have the same pixel size as the image, so one check is enough. If it doesn't match your model, resample the image first, for example to 50 cm with the `rio` command that comes with Rasterio:

```
rio warp orthomosaic.tif resampled.tif --res 0.5 --resampling average
```

The numbers are in the units of the CRS. In EPSG:4326 these are degrees, so add `--dst-crs` with a CRS in metres, such as the UTM zone of your area.

## Segmentation masks

Save each mask over its tile, with the same name and size:

```
import orthotile
import rasterio

tiler = orthotile.Tiler("orthomosaic.tif", "tiles")
tiler.generate_tiles(tile_dimensions=512, overlap=64)

for path in tiler.out.glob("rgba_*.tiff"):
    with rasterio.open(path) as tile:
        pixels = tile.read([1, 2, 3])
        profile = tile.profile
    mask = model(pixels)  # your model, returns a (512, 512) uint8 array
    profile.update(count=1, dtype="uint8")
    with rasterio.open(path, "w", **profile) as file:
        file.write(mask, 1)

stitcher = orthotile.Stitcher(**tiler.get_metadata)
mask_path = stitcher.stitch(cleanup_tiles=True)
```

- `tile.read()` returns `(bands, height, width)`, the order PyTorch uses. For other frameworks, use `numpy.moveaxis(pixels, 0, -1)`.
- For scores instead of classes, set `dtype="float32"`. For one band per class, raise `count`.
- Skipped blank tiles are 0 in the stitched mask.

## Test for seams

Take a small image that your model can process in one go, without blank areas. Then compare the scores of the tiles with the scores of the whole image, for a few overlaps:

```
import numpy as np
import orthotile
import rasterio

with rasterio.open("small.tif") as image:
    whole = model(image.read([1, 2, 3]))  # your model, returns (classes, height, width) scores

for overlap in (0, 64, 128, 192):
    tiler = orthotile.Tiler("small.tif", f"seams_{overlap}")
    tiler.generate_tiles(tile_dimensions=512, overlap=overlap)
    for path in tiler.out.glob("rgba_*.tiff"):
        with rasterio.open(path) as tile:
            scores = model(tile.read([1, 2, 3]))
            profile = tile.profile
        profile.update(count=len(scores), dtype="float32")
        with rasterio.open(path, "w", **profile) as file:
            file.write(scores.astype("float32"))
    with rasterio.open(orthotile.Stitcher(**tiler.get_metadata).stitch()) as file:
        error = np.abs(file.read() - whole)
    # the border is padded differently, so leave it out
    print(overlap, error[:, 100:-100, 100:-100].max())
```

Compare scores, not classes. Seams can be there before you see them in a mask. Use the smallest overlap with an error you can accept, and see [how to choose the first one](<https://abhitronix.github.io/Orthotile/latest/how-it-works/index.md#overlap-for-convolutional-models>).

## Detections as map coordinates

Use the transform of the tile, before you save anything over it:

```
import rasterio

with rasterio.open("tiles/rgba_448_896.tiff") as tile:
    left, top = tile.xy(y_min, x_min, offset="ul")
    right, bottom = tile.xy(y_max, x_max, offset="ul")
    crs = tile.crs
```

## Detections as GeoJSON

GeoJSON opens in QGIS, in web maps and on GitHub. It uses longitude and latitude, so the corners are converted:

```
import json

import rasterio
from rasterio.warp import transform_geom

features = []
for path in tiler.out.glob("rgba_*.tiff"):
    with rasterio.open(path) as tile:
        # your model, returns boxes in pixels of the tile
        for x_min, y_min, x_max, y_max, label, score in detect(tile.read([1, 2, 3])):
            corners = [
                (x_min, y_min),
                (x_min, y_max),
                (x_max, y_max),
                (x_max, y_min),
                (x_min, y_min),
            ]
            ring = [tile.xy(y, x, offset="ul") for x, y in corners]
            box = {"type": "Polygon", "coordinates": [ring]}
            features.append(
                {
                    "type": "Feature",
                    "geometry": transform_geom(tile.crs, "EPSG:4326", box),
                    "properties": {"label": label, "score": score},
                }
            )

with open("detections.geojson", "w") as file:
    json.dump({"type": "FeatureCollection", "features": features}, file)
```

> [!NOTE]
>
> **Overlap finds some objects twice**
>
> An object in the overlap is on two tiles, so you get two boxes for it. Merge them with non-maximum suppression, for example [`torchvision.ops.nms`](<https://docs.pytorch.org/vision/stable/generated/torchvision.ops.nms.html>). If the image fits in memory, [SAHI](<https://github.com/obss/sahi>) does this for you.
