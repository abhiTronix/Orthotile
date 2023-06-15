# -*- coding: utf-8 -*-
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

"""
A python library for generating tiles of given dimensions from a original orthomosaic TIFF image.

Usage example:

  import orthotile

  otiles = orthotile.Tiler(orthomosaic_image_path)
  otiles.generate_tiles(tile_dimensions)

you will generate and save RGBA TIFF tiles of given dimensions.
"""

from osgeo import gdal
from concurrent.futures import ThreadPoolExecutor, as_completed
from .utils import (
    tile_rgb,
    tile_alpha,
    channels_to_RGBA,
    get_img_filelist,
    delete_channel_files,
)
from tqdm import tqdm
import numpy as np
import pathlib

__author__ = "Abhishek Singh Thakur"
__copyright__ = "Copyright (c) 2023 Abhishek Thakur(@abhiTronix) <abhi.una12@gmail.com>"
__license__ = "Apache-2.0 license"
__email__ = "abhi.una12@gmail.com"
__version__ = "0.1.0"

valid_channels = ["r", "g", "b", "a"]
channels_indexes = {"r": 1, "g": 2, "b": 3, "a": 4}


class Tiler(object):
    """Interface for the Orthomosaic TIFF Image Tiler."""

    def __init__(
        self,
        orthomosaic_image_path=None,
        output_folderpath=".",
    ):
        assert not (
            orthomosaic_image_path is None
        ), "No input. Kindly provide a valid orthomosaic TIFF image file."
        orthomosaic_img_path = pathlib.Path(orthomosaic_image_path)
        assert (
            orthomosaic_img_path.is_file() and orthomosaic_img_path.suffix == ".tif"
        ), f"Image file `{orthomosaic_img_path.resolve()}` doesn't exist or invalid, Kindly provide a valid orthomosaic TIFF image file."
        try:
            self.dataset = gdal.Open(str(orthomosaic_img_path.resolve()))
        except Exception as e:
            print(str(e))
            raise ValueError(
                f"Invalid input. Failed to open `{orthomosaic_img_path.name}` image."
            )
        self.out = pathlib.Path(output_folderpath).resolve()
        self.channel_shape = None

    def __generate_tile_rgba(self, channel, tile_dimensions):
        """Internal method for multithreaded image tiler"""
        assert channel in valid_channels, "Invalid channel detected"
        band = self.dataset.GetRasterBand(channels_indexes[channel])
        ch_array = np.asarray(band.ReadAsArray())
        if self.channel_shape is None:
            self.channel_shape = ch_array.shape
        if channel == "a":
            img_files = get_img_filelist(self.out)
            tile_alpha(img_files, ch_array, self.out, pref=channel, d=tile_dimensions)
        else:
            tile_rgb(ch_array, self.out, pref=channel, d=tile_dimensions)
        # cleanup
        del band
        del ch_array

    def generate_tiles(self, tile_dimensions=256):
        """Method for generating tiles of given dimensions from a original orthomosaic TIFF image.

        Parameters:
        tile_dimensions (int): dimension of output tiles
        """
        print("Generating channels files. Please wait...")
        # multithreaded tiling
        with tqdm(total=len(valid_channels)) as pbar:
            with ThreadPoolExecutor(max_workers=1) as ex:
                futures = [
                    ex.submit(self.__generate_tile_rgba, channel, tile_dimensions)
                    for channel in valid_channels
                ]
                for future in as_completed(futures):
                    result = future.result()
                    pbar.update(1)

        img_files = get_img_filelist(self.out)
        try:
            print("Merging channel files...")
            channels_to_RGBA(img_files, self.out)
            print("Cleaning leftover files...")
            delete_channel_files(img_files, self.out)
        except Exception as e:
            raise RuntimeError(str(e))
        print("Tiling operation completed successfully!!!")

    @property
    def get_tile_coordinates(self):
        """
        A property object that dumps coordinates of each valid tile.

        **Returns:** list
        """
        return get_img_filelist(self.out)

    @property
    def get_metadata(self):
        """
        A property object that dumps output metadata.

        **Returns:** list
        """
        return {"output_folder": self.out, "tile_shape": self.channel_shape}
