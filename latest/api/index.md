# API

```
from orthotile import Tiler, Stitcher
```

## Tiler

### `Tiler(orthomosaic_image_path, output_folderpath=".")`

Opens an orthomosaic and reads its size and georeferencing.

| Parameter | Type | Description |
| --- | --- | --- |
| `orthomosaic_image_path` | `str`, `Path` | An 8-bit RGB or RGBA image, `.tif` or `.tiff` |
| `output_folderpath` | `str`, `Path` | Folder for the tiles, created if missing |

Raises `ValueError` if the file is missing, can't be read, or has other bands or data types.

### `generate_tiles(tile_dimensions=256, pad_edges=True, overlap=0)`

Saves the tiles as `rgba_{row}_{column}.tiff`. [Guide](<https://abhitronix.github.io/Orthotile/latest/tiling/index.md>)

| Parameter | Type | Description |
| --- | --- | --- |
| `tile_dimensions` | `int` | Width and height of the tiles in pixels |
| `pad_edges` | `bool` | Fill up the tiles at the right and bottom edges, or leave them out |
| `overlap` | `int` | Pixels that neighbouring tiles share, from 0 to half of `tile_dimensions` |

Raises `ValueError` for invalid sizes, and `FileExistsError` if the folder already has tiles.

### `get_metadata`

Property. A dictionary with the parameters of `Stitcher`. Raises `RuntimeError` before `generate_tiles()` was called.

### `get_tile_coordinates`

Property. A sorted list with the `(row, column)` of each tile in the output folder.

### `out`

The output folder as an absolute `Path`.

## Stitcher

### `Stitcher(tiles_folder_path, orthomosaic_channel_width, orthomosaic_channel_height, tiles_size, crs=None, transform=None, overlap=0)`

Use `Stitcher(**tiler.get_metadata)`, or pass the values yourself.

| Parameter | Type | Description |
| --- | --- | --- |
| `tiles_folder_path` | `str`, `Path` | Folder of the tiles |
| `orthomosaic_channel_width` | `int` | Width of the original orthomosaic in pixels |
| `orthomosaic_channel_height` | `int` | Height of the original orthomosaic in pixels |
| `tiles_size` | `int` | Width and height of the tiles in pixels |
| `crs` | `CRS`, `str` | CRS of the original. Read from the first tile if not given |
| `transform` | `Affine` | Transform of the original. Read from the first tile if not given |
| `overlap` | `int` | The overlap the tiles were generated with |

Raises `ValueError` if the folder is missing or a size is invalid.

### `stitch(cleanup_tiles=False)`

Saves the stitched image in the tiles folder and returns its `Path`. [Guide](<https://abhitronix.github.io/Orthotile/latest/stitching/index.md>)

| Parameter | Type | Description |
| --- | --- | --- |
| `cleanup_tiles` | `bool` | Delete the tiles after the saved image was compared with them |

Raises `ValueError` if there are no tiles, they don't fit the given sizes, or they have different bands or data types. Raises `OSError` if the image can't be saved completely. The tiles are kept in all these cases.

## Logging

Orthotile uses Python's `logging`, with the logger name `orthotile`.
