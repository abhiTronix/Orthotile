# Orthotile


A python library for generating tiles of given dimensions from a original orthomosaic TIFF image.

## Usage example

```python
import orthotile

# intialize class with suitable orthomosaic TIFF image and output folder path
otiles = orthotile.Tiler(orthomosaic_image_path="orthomosaic_image.tiff", output_folderpath=".")
# generate tiles of given dimension
otiles.generate_tiles(tile_dimensions=512)
```

## Module installation

Installing from the source should be as simple as running:

```sh
python -m pip install .
```
