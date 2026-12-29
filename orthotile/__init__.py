"""
===============================================
orthotile library source-code is deployed under the Apache 2.0 License:

Copyright (c) 2023 Abhishek Thakur(@abhiTronix) <abhi.una12@gmail.com>

Licensed under the Apache License, Version 2.0 (the "License");
you may not use this file except in compliance with the License.
You may obtain a copy of the License at

   http://www.apache.org/licenses/LICENSE-2.0

Unless required by applicable law or agreed to in writing, software
distributed under the License is distributed on an "AS IS" BASIS,
WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
See the License for the specific language governing permissions and
limitations under the License.
===============================================
"""

# import the necessary packages
import io
import logging
from datetime import datetime
from importlib.metadata import version
from itertools import product
from pathlib import Path

import numpy as np
import rasterio
from PIL import Image
from rasterio.errors import RasterioIOError
from rasterio.windows import Window
from tqdm import tqdm

from .utils import get_tile_coordinates, get_tile_path, validate_size

__all__ = ["Stitcher", "Tiler"]
__author__ = "Abhishek Thakur (@abhiTronix) <abhi.una12@gmail.com>"
__version__ = version("orthotile")

# define logger
logger = logging.getLogger(__name__)


class Tiler:
    """
    Splits an orthomosaic TIFF image into RGBA tiles named `rgba_{row}_{column}.tiff`, where `row`
    and `column` are the position of the tile's top-left pixel in the orthomosaic.
    """

    def __init__(self, orthomosaic_image_path: str | Path, output_folderpath: str | Path = "."):
        """
        Parameters:
            orthomosaic_image_path (string/Path): path of an 8-bit RGB or RGBA TIFF image.
            output_folderpath (string/Path): folder for the tiles, created if missing.
        """
        self.image_path = Path(orthomosaic_image_path).resolve()
        if not self.image_path.is_file() or self.image_path.suffix.lower() not in (".tif", ".tiff"):
            raise ValueError(f"`{self.image_path}` doesn't exist or isn't a TIFF image file.")
        try:
            with rasterio.open(self.image_path) as dataset:
                self.width, self.height = dataset.width, dataset.height
                bands, dtypes = dataset.count, set(dataset.dtypes)
        except RasterioIOError as e:
            raise ValueError(f"Failed to open `{self.image_path}` as a TIFF image.") from e
        if bands not in (3, 4) or dtypes != {"uint8"}:
            raise ValueError(
                f"Only 8-bit RGB and RGBA images are supported, but `{self.image_path.name}` "
                f"has {bands} band(s) of type {', '.join(sorted(dtypes))}."
            )
        self.out = Path(output_folderpath).resolve()
        self.tiles_size = None

    def generate_tiles(self, tile_dimensions: int = 256, pad_edges: bool = True) -> None:
        """
        Generates square tiles of the given dimension. Blank (fully white) tiles are skipped.

        Parameters:
            tile_dimensions (int): width and height of the tiles in pixels.
            pad_edges (bool): what to do with the right and bottom edges if the image size isn't a
                multiple of `tile_dimensions`. `True` fills up these tiles with transparent pixels,
                `False` leaves the edges out.
        """
        size = validate_size("tile_dimensions", tile_dimensions)
        rows = range(0, self.height if pad_edges else self.height - self.height % size, size)
        columns = range(0, self.width if pad_edges else self.width - self.width % size, size)
        if not rows or not columns:
            raise ValueError(
                f"`tile_dimensions` {size} is larger than the {self.width}x{self.height} image. "
                "Use smaller tiles or `pad_edges=True`."
            )
        if not pad_edges and (self.height % size or self.width % size):
            logger.warning(
                "Leaving out the last %d column(s) and %d row(s) of the image.",
                self.width % size,
                self.height % size,
            )

        self.out.mkdir(parents=True, exist_ok=True)
        # tiles of another image or size would get mixed up with the new ones
        if get_tile_coordinates(self.out):
            raise FileExistsError(
                f"`{self.out}` already has tiles. Remove them or use another folder."
            )

        with rasterio.open(self.image_path) as dataset:
            for row, column in tqdm(
                product(rows, columns), total=len(rows) * len(columns), desc="Tiling"
            ):
                height, width = min(size, self.height - row), min(size, self.width - column)
                bands = dataset.read(window=Window(column, row, width, height))
                if (bands[:3] == 255).all():
                    continue
                tile = np.zeros((size, size, 4), dtype=np.uint8)
                tile[:height, :width, :3] = np.moveaxis(bands[:3], 0, -1)
                tile[:height, :width, 3] = bands[3] if len(bands) == 4 else 255
                Image.fromarray(tile).save(get_tile_path(self.out, row, column))
        self.tiles_size = size

    @property
    def get_tile_coordinates(self) -> list[tuple[int, int]]:
        """
        A property object that dumps `(row, column)` coordinates of each generated tile.

        **Returns:** A list of tuples
        """
        return get_tile_coordinates(self.out)

    @property
    def get_metadata(self) -> dict:
        """
        A property object that dumps the parameters `Stitcher` needs to stitch the tiles.

        **Returns:** A dictionary
        """
        if self.tiles_size is None:
            raise RuntimeError("No metadata yet. Call `generate_tiles()` first.")
        return {
            "tiles_folder_path": self.out,
            "orthomosaic_channel_width": self.width,
            "orthomosaic_channel_height": self.height,
            "tiles_size": self.tiles_size,
        }


class Stitcher:
    """
    Stitches tiles generated by `Tiler` back into one image. Missing tiles stay transparent.
    """

    def __init__(
        self,
        tiles_folder_path: str | Path,
        orthomosaic_channel_width: int,
        orthomosaic_channel_height: int,
        tiles_size: int,
    ):
        """
        Parameters:
            tiles_folder_path (string/Path): folder of the tiles.
            orthomosaic_channel_width (int): width of the original orthomosaic in pixels.
            orthomosaic_channel_height (int): height of the original orthomosaic in pixels.
            tiles_size (int): width and height of the tiles in pixels.
        """
        self.tiles_folder_path = Path(tiles_folder_path)
        if not self.tiles_folder_path.is_dir():
            raise ValueError(f"Tiles folder `{self.tiles_folder_path.resolve()}` doesn't exist.")
        self.width = validate_size("orthomosaic_channel_width", orthomosaic_channel_width)
        self.height = validate_size("orthomosaic_channel_height", orthomosaic_channel_height)
        self.tiles_size = validate_size("tiles_size", tiles_size)

    def stitch(self, extension: str = ".png", cleanup_tiles: bool = False) -> None:
        """
        Stitches the tiles and saves the image as `{timestamp}_rgba{extension}` in the tiles folder.

        Parameters:
            extension (string): file extension of the image. Its format must support transparency.
            cleanup_tiles (bool): delete the tiles after the image is saved?
        """
        # fail before the long work, not after it
        try:
            Image.new("RGBA", (1, 1)).save(
                io.BytesIO(), Image.registered_extensions()[extension.lower()]
            )
        except (KeyError, OSError) as e:
            raise ValueError(f"Can't save an RGBA image with `{extension}` extension.") from e
        coordinates = get_tile_coordinates(self.tiles_folder_path)
        if not coordinates:
            raise ValueError(f"No tiles found in `{self.tiles_folder_path.resolve()}`.")

        # ponytail: whole image in memory (4 bytes per pixel), write windows with rasterio if too big
        image = Image.new("RGBA", (self.width, self.height))
        for row, column in tqdm(coordinates, desc="Stitching"):
            path = get_tile_path(self.tiles_folder_path, row, column)
            # opened by path, Pillow would memory-map the tile and Windows couldn't delete it
            with path.open("rb") as file, Image.open(file) as tile:
                if (
                    tile.size != (self.tiles_size,) * 2
                    or row >= self.height
                    or column >= self.width
                ):
                    raise ValueError(
                        f"Tile `{path.name}` of size {tile.size} doesn't fit a {self.width}x"
                        f"{self.height} image with tiles of size {self.tiles_size}."
                    )
                image.paste(tile, (column, row))

        timestamp = datetime.now().strftime("%Y_%m_%d-%I_%M_%S_%p")
        save_path = self.tiles_folder_path / f"{timestamp}_rgba{extension}"
        image.save(save_path, compress_level=1)
        logger.info("Saved orthomosaic image at `%s`.", save_path)
        if cleanup_tiles:
            for row, column in coordinates:
                get_tile_path(self.tiles_folder_path, row, column).unlink(missing_ok=True)
