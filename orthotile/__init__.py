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
import logging
import warnings
from datetime import datetime
from importlib.metadata import version
from itertools import product
from pathlib import Path

import numpy as np
import rasterio
from rasterio.crs import CRS
from rasterio.errors import NotGeoreferencedWarning, RasterioIOError
from rasterio.io import MemoryFile
from rasterio.transform import Affine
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
    and `column` are the position of the tile's top-left pixel in the orthomosaic. Tiles keep the
    georeferencing (CRS and transform) of the orthomosaic.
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
            with warnings.catch_warnings():
                # plain images are supported too
                warnings.simplefilter("ignore", NotGeoreferencedWarning)
                with rasterio.open(self.image_path) as dataset:
                    self.width, self.height = dataset.width, dataset.height
                    self.crs, self.transform = dataset.crs, dataset.transform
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
        Generates square tiles of the given dimension. Blank tiles (fully white, transparent or
        nodata) are skipped.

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

        with warnings.catch_warnings():
            warnings.simplefilter("ignore", NotGeoreferencedWarning)
            with rasterio.open(self.image_path) as dataset:
                for row, column in tqdm(
                    product(rows, columns), total=len(rows) * len(columns), desc="Tiling"
                ):
                    height, width = min(size, self.height - row), min(size, self.width - column)
                    window = Window(column, row, width, height)
                    bands = dataset.read(window=window)
                    alpha = bands[3] if len(bands) == 4 else dataset.dataset_mask(window=window)
                    if (bands[:3] == 255).all() or not alpha.any():
                        continue
                    tile = np.zeros((4, size, size), dtype=np.uint8)
                    tile[:3, :height, :width] = bands[:3]
                    tile[3, :height, :width] = alpha
                    # GDAL doesn't report a full disk, so the file is written without it
                    with MemoryFile() as memory:
                        with memory.open(
                            driver="GTiff",
                            width=size,
                            height=size,
                            count=4,
                            dtype="uint8",
                            crs=self.crs,
                            transform=dataset.window_transform(window),
                        ) as file:
                            file.write(tile)
                        get_tile_path(self.out, row, column).write_bytes(memory.read())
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
            "crs": self.crs,
            "transform": self.transform,
        }


class Stitcher:
    """
    Stitches tiles generated by `Tiler`, or a model's output for them, back into one GeoTIFF image.
    Missing tiles are filled with zeros, which is transparent in RGBA images.
    """

    def __init__(
        self,
        tiles_folder_path: str | Path,
        orthomosaic_channel_width: int,
        orthomosaic_channel_height: int,
        tiles_size: int,
        crs: CRS | str | None = None,
        transform: Affine | None = None,
    ):
        """
        Parameters:
            tiles_folder_path (string/Path): folder of the tiles.
            orthomosaic_channel_width (int): width of the original orthomosaic in pixels.
            orthomosaic_channel_height (int): height of the original orthomosaic in pixels.
            tiles_size (int): width and height of the tiles in pixels.
            crs (CRS/string): coordinate reference system of the original orthomosaic.
            transform (Affine): transform of the original orthomosaic.
        """
        self.tiles_folder_path = Path(tiles_folder_path)
        if not self.tiles_folder_path.is_dir():
            raise ValueError(f"Tiles folder `{self.tiles_folder_path.resolve()}` doesn't exist.")
        self.width = validate_size("orthomosaic_channel_width", orthomosaic_channel_width)
        self.height = validate_size("orthomosaic_channel_height", orthomosaic_channel_height)
        self.tiles_size = validate_size("tiles_size", tiles_size)
        self.crs, self.transform = crs, transform

    def stitch(self, cleanup_tiles: bool = False) -> Path:
        """
        Stitches the tiles and saves the image as `{timestamp}_stitched.tiff` in the tiles folder.
        It has the same number of bands and data type as the tiles.

        Parameters:
            cleanup_tiles (bool): delete the tiles after the image is saved?

        **Returns:** Path of the saved image
        """
        coordinates = get_tile_coordinates(self.tiles_folder_path)
        if not coordinates:
            raise ValueError(f"No tiles found in `{self.tiles_folder_path.resolve()}`.")

        timestamp = datetime.now().strftime("%Y_%m_%d-%I_%M_%S_%p")
        save_path = self.tiles_folder_path / f"{timestamp}_stitched.tiff"
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", NotGeoreferencedWarning)
                self._write(save_path, coordinates)
                self._check(save_path, coordinates)
        except BaseException:
            # never leave a partial image behind
            save_path.unlink(missing_ok=True)
            raise
        logger.info("Saved orthomosaic image at `%s`.", save_path)
        if cleanup_tiles:
            for row, column in coordinates:
                get_tile_path(self.tiles_folder_path, row, column).unlink(missing_ok=True)
        return save_path

    def _write(self, save_path: Path, coordinates: list[tuple[int, int]]) -> None:
        """
        Writes the tiles into one image, tile by tile to keep memory usage low.

        Parameters:
            save_path (Path): path of the image.
            coordinates (list): `(row, column)` coordinates of the tiles.
        """
        row, column = coordinates[0]
        with rasterio.open(get_tile_path(self.tiles_folder_path, row, column)) as tile:
            bands, dtype = tile.count, tile.dtypes[0]
            # tiles that aren't a model's output have their own georeferencing
            crs = self.crs or tile.crs
            transform = self.transform or tile.window_transform(Window(-column, -row, 1, 1))

        with rasterio.open(
            save_path,
            "w",
            driver="GTiff",
            width=self.width,
            height=self.height,
            count=bands,
            dtype=dtype,
            crs=crs,
            transform=transform,
            tiled=True,
            blockxsize=512,
            blockysize=512,
            compress="deflate",
            zlevel=1,
            num_threads="all_cpus",
            bigtiff="if_safer",
        ) as image:
            for row, column in tqdm(coordinates, desc="Stitching"):
                path = get_tile_path(self.tiles_folder_path, row, column)
                with rasterio.open(path) as tile:
                    if (
                        tile.shape != (self.tiles_size,) * 2
                        or row >= self.height
                        or column >= self.width
                    ):
                        raise ValueError(
                            f"Tile `{path.name}` of size {tile.shape[::-1]} doesn't fit a "
                            f"{self.width}x{self.height} image with tiles of size "
                            f"{self.tiles_size}."
                        )
                    if tile.count != bands or tile.dtypes[0] != dtype:
                        raise ValueError(
                            f"Tile `{path.name}` has {tile.count} band(s) of type {tile.dtypes[0]}, "
                            f"but the first tile has {bands} of type {dtype}. All must be the same."
                        )
                    source, target = self._get_windows(row, column)
                    image.write(tile.read(window=source), window=target)

    def _check(self, save_path: Path, coordinates: list[tuple[int, int]]) -> None:
        """
        Compares the saved image with the tiles, because GDAL doesn't report a full disk.

        Parameters:
            save_path (Path): path of the image.
            coordinates (list): `(row, column)` coordinates of the tiles.
        """
        with rasterio.open(save_path) as image:
            for row, column in tqdm(coordinates, desc="Checking"):
                source, target = self._get_windows(row, column)
                with rasterio.open(get_tile_path(self.tiles_folder_path, row, column)) as tile:
                    if image.read(window=target).tobytes() != tile.read(window=source).tobytes():
                        raise OSError(f"Failed to save `{save_path}`. Is the disk full?")

    def _get_windows(self, row: int, column: int) -> tuple[Window, Window]:
        """
        Returns the part of a tile that is inside the image, and its place in the image.

        Parameters:
            row (int): top pixel row of the tile.
            column (int): left pixel column of the tile.

        **Returns:** A tuple of two windows
        """
        width = min(self.tiles_size, self.width - column)
        height = min(self.tiles_size, self.height - row)
        return Window(0, 0, width, height), Window(column, row, width, height)
