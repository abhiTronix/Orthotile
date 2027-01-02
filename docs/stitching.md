# Stitch tiles into one image

```python
stitcher = orthotile.Stitcher(**tiler.get_metadata)
image_path = stitcher.stitch()
```

`get_metadata` has everything `Stitcher` needs. In another script, pass the values yourself:

```python
stitcher = orthotile.Stitcher(
    tiles_folder_path="tiles",
    orthomosaic_channel_width=57588,
    orthomosaic_channel_height=47222,
    tiles_size=512,
    overlap=64,
)
```

Without `crs` and `transform`, they are read from the first tile. If a model saved over the tiles without keeping the georeferencing, pass them too.

## The saved image

The image is saved in the tiles folder as `{timestamp}_stitched.tiff`, and `stitch()` returns its path. It is a compressed GeoTIFF with the same bands and data type as the tiles. All tiles need to have the same bands and data type.

Missing tiles are filled with 0, which is transparent in RGBA images.

If the tile positions don't match the image size, tile size and overlap you gave, `stitch()` raises a `ValueError` instead of saving a wrong image.

## Delete the tiles

```python
stitcher.stitch(cleanup_tiles=True)
```

The saved image is read again and compared with the tiles before they are deleted. If anything is missing, for example because the disk is full, you get an `OSError`, the broken image is removed, and the tiles stay.

!!! warning "With masks, this deletes your masks"

    If you saved masks over the tiles, the stitched mask is the only copy left. The original orthomosaic is never changed.

## Memory and file size

`GDAL_CACHEMAX` limits memory here too, but don't set it too low when you use overlap, or a tile size that isn't a multiple of 512. The saved image is made of 512x512 blocks, and a block that no longer fits in the cache before all its tiles are written is saved twice. The result is correct, but the file gets larger.

The cache should hold two rows of blocks: image width × 1024 × bands × bytes per value. For a 20000 pixel wide RGBA image that is 82 MB. With a limit of 64 MB, the saved image in our benchmark was 2008 MB instead of 1312 MB. The default limit, 5% of your RAM, is almost always enough.
