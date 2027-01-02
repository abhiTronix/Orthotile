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
import re
from pathlib import Path

# only files written by the Tiler, never other TIFFs that share the folder
TILE_NAME = re.compile(r"rgba_(\d+)_(\d+)\.tiff")


def get_tile_path(folder: str | Path, row: int, column: int) -> Path:
    """
    Returns the path of the tile whose top-left pixel is at the given row and column.

    Parameters:
        folder (string/Path): folder of the tiles.
        row (int): top pixel row of the tile.
        column (int): left pixel column of the tile.

    **Returns:** A Path
    """
    return Path(folder) / f"rgba_{row}_{column}.tiff"


def get_tile_coordinates(folder: str | Path) -> list[tuple[int, int]]:
    """
    Returns sorted `(row, column)` coordinates of all tiles in the given folder.

    Parameters:
        folder (string/Path): folder of the tiles.

    **Returns:** A list of tuples
    """
    names = (TILE_NAME.fullmatch(path.name) for path in Path(folder).iterdir())
    return sorted((int(name[1]), int(name[2])) for name in names if name)


def validate_size(name: str, value: int) -> int:
    """
    Validates that the given value is a positive integer.

    Parameters:
        name (string): name of the parameter, for the error message.
        value (int): value to validate.

    **Returns:** The same value
    """
    if not isinstance(value, int) or value <= 0:
        raise ValueError(f"Invalid `{name}` value: {value!r}. It must be a positive integer.")
    return value


def validate_overlap(overlap: int, size: int) -> int:
    """
    Validates that the given overlap is a whole number from 0 to half the tile size.

    Parameters:
        overlap (int): overlap of neighbouring tiles in pixels.
        size (int): width and height of the tiles in pixels.

    **Returns:** The same overlap
    """
    if not isinstance(overlap, int) or not 0 <= overlap <= size // 2:
        raise ValueError(
            f"Invalid `overlap` value: {overlap!r}. It must be a whole number from 0 to "
            f"{size // 2}, which is half the tile size."
        )
    return overlap
