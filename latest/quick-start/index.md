# Quick start

This script finds the green fields in an aerial photo of Kansas. It runs as it is: the "model" is a one-line colour threshold, so there is nothing to train or download except the 2304x1408 sample image.

## 1\. Run it

quick\_start.py

```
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

## 2\. Read the result

The script prints the path of the stitched mask, `tiles/{timestamp}_stitched.tiff`. It has the size, CRS and transform of the photo:

```
with rasterio.open("fields.tif") as photo, rasterio.open("tiles/..._stitched.tiff") as mask:
    print(mask.shape == photo.shape, mask.crs == photo.crs, mask.transform == photo.transform)
    # True True True
```

To see it on a map, drag `fields.tif` and the mask into [QGIS](<https://qgis.org>). The mask lies exactly over the fields.

![The aerial photo with the stitched mask over it: every irrigated field is marked in bright green](<https://abhitronix.github.io/Orthotile/latest/assets/demo-still.webp>)

## Next steps

- Put [your own model](<https://abhitronix.github.io/Orthotile/latest/models/index.md>) in the loop.
- See [how the tiles fit together](<https://abhitronix.github.io/Orthotile/latest/how-it-works/index.md>), and choose a tile size and overlap.
