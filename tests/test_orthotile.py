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
from importlib.metadata import version

import numpy as np
import pytest
import rasterio
from rasterio.crs import CRS
from rasterio.errors import NotGeoreferencedWarning
from rasterio.transform import Affine, from_origin

import orthotile
from orthotile import Stitcher, Tiler


def random_pixels(height=64, width=96, bands=4, dtype=np.uint8):
    """Returns random pixels without any blank tile."""
    return np.random.default_rng(0).integers(1, 250, (height, width, bands), dtype=dtype)


def save_tiff(path, pixels, **profile):
    """Saves `(height, width, bands)` pixels as TIFF image."""
    height, width, bands = pixels.shape
    with rasterio.open(
        path,
        "w",
        driver="GTiff",
        width=width,
        height=height,
        count=bands,
        dtype=pixels.dtype,
        **profile,
    ) as dataset:
        dataset.write(np.moveaxis(pixels, -1, 0))
    return path


def read_image(path):
    """Returns pixels of an image file."""
    with rasterio.open(path) as image:
        return np.moveaxis(image.read(), 0, -1)


def file_names(folder):
    """Returns sorted names of all files in a folder."""
    return sorted(path.name for path in folder.iterdir())


@pytest.fixture
def make_tiler(tmp_path):
    """Returns a function that creates a Tiler for given pixels, with `tmp_path/tiles` as output."""

    def _make_tiler(pixels, name="image.tif", **profile):
        return Tiler(save_tiff(tmp_path / name, pixels, **profile), tmp_path / "tiles")

    return _make_tiler


def stitch(tiler, **kwargs):
    """Stitches tiles of the given Tiler and returns pixels of the saved image."""
    return read_image(Stitcher(**tiler.get_metadata).stitch(**kwargs))


def test_version():
    assert orthotile.__version__ == version("orthotile")


# ==== tiling and stitching back ====


@pytest.mark.parametrize(
    "height, width, size",
    [
        (64, 96, 32),  # exact multiple
        (70, 100, 32),  # both edges padded
        (64, 100, 32),  # right edge padded
        (70, 96, 32),  # bottom edge padded
        (20, 30, 64),  # tile larger than the image
        (5, 7, 1),  # smallest tile
    ],
)
@pytest.mark.parametrize("bands", [3, 4])
def test_round_trip_is_lossless(make_tiler, height, width, size, bands):
    pixels = random_pixels(height, width, bands)
    tiler = make_tiler(pixels)
    tiler.generate_tiles(size)
    stitched = stitch(tiler)
    assert stitched.shape == (height, width, 4)
    np.testing.assert_array_equal(stitched[..., :bands], pixels)
    if bands == 3:
        assert (stitched[..., 3] == 255).all()


def test_tile_content_and_padding(make_tiler):
    pixels = random_pixels(40, 50)
    tiler = make_tiler(pixels)
    tiler.generate_tiles(32)
    assert tiler.get_tile_coordinates == [(0, 0), (0, 32), (32, 0), (32, 32)]
    assert file_names(tiler.out) == [f"rgba_{r}_{c}.tiff" for r in (0, 32) for c in (0, 32)]
    np.testing.assert_array_equal(read_image(tiler.out / "rgba_0_0.tiff"), pixels[:32, :32])
    corner = read_image(tiler.out / "rgba_32_32.tiff")
    assert corner.shape == (32, 32, 4)
    np.testing.assert_array_equal(corner[:8, :18], pixels[32:, 32:])
    assert not corner[8:].any()
    assert not corner[:, 18:].any()


def test_pad_edges_disabled(make_tiler, caplog):
    pixels = random_pixels(70, 100)
    tiler = make_tiler(pixels)
    tiler.generate_tiles(32, pad_edges=False)
    assert "last 4 column(s) and 6 row(s)" in caplog.text
    assert tiler.get_tile_coordinates == [(r, c) for r in (0, 32) for c in (0, 32, 64)]
    stitched = stitch(tiler)
    assert stitched.shape == pixels.shape
    np.testing.assert_array_equal(stitched[:64, :96], pixels[:64, :96])
    assert not stitched[64:].any()
    assert not stitched[:, 96:].any()


def test_pad_edges_disabled_without_remainder(make_tiler, caplog):
    tiler = make_tiler(random_pixels(64, 96))
    tiler.generate_tiles(32, pad_edges=False)
    assert not caplog.records
    assert len(tiler.get_tile_coordinates) == 6


def test_pad_edges_disabled_with_too_large_tile(make_tiler):
    tiler = make_tiler(random_pixels(64, 96))
    with pytest.raises(ValueError, match="larger than the 96x64 image"):
        tiler.generate_tiles(80, pad_edges=False)


def test_blank_tiles_are_skipped(make_tiler):
    pixels = random_pixels(40, 64)
    pixels[:32, :32] = 255
    # blank edge tile: padding must not hide that it's blank
    pixels[32:, 32:, :3] = 255
    tiler = make_tiler(pixels)
    tiler.generate_tiles(32)
    assert tiler.get_tile_coordinates == [(0, 32), (32, 0)]
    assert not stitch(tiler)[:32, :32].any()


@pytest.mark.parametrize(
    "color", [(255, 0, 0), (0, 255, 0), (0, 0, 255), (255, 255, 0), (255, 0, 255), (0, 255, 255)]
)
def test_saturated_color_is_not_blank(make_tiler, color):
    pixels = random_pixels(32, 64)
    pixels[:, :32] = (*color, 255)
    tiler = make_tiler(pixels)
    tiler.generate_tiles(32)
    assert file_names(tiler.out) == ["rgba_0_0.tiff", "rgba_0_32.tiff"]
    np.testing.assert_array_equal(stitch(tiler), pixels)


def test_transparent_pixels_are_kept(make_tiler):
    pixels = random_pixels()
    pixels[:, ::2, 3] = 0
    tiler = make_tiler(pixels)
    tiler.generate_tiles(32)
    np.testing.assert_array_equal(stitch(tiler), pixels)


def test_transparent_tiles_are_skipped(make_tiler):
    pixels = random_pixels(32, 64)
    pixels[:, :32, 3] = 0
    tiler = make_tiler(pixels)
    tiler.generate_tiles(32)
    assert tiler.get_tile_coordinates == [(0, 32)]


def test_nodata_is_transparent(make_tiler):
    pixels = random_pixels(32, 96, bands=3)
    pixels[:, :40] = 0
    tiler = make_tiler(pixels, nodata=0)
    tiler.generate_tiles(32)
    assert tiler.get_tile_coordinates == [(0, 32), (0, 64)]
    stitched = stitch(tiler)
    np.testing.assert_array_equal(stitched[..., :3], pixels)
    assert not stitched[:, :40, 3].any()
    assert (stitched[:, 40:, 3] == 255).all()


def test_black_without_nodata_is_kept(make_tiler):
    tiler = make_tiler(np.zeros((32, 64, 3), np.uint8))
    tiler.generate_tiles(32)
    assert len(tiler.get_tile_coordinates) == 2


# ==== overlap ====


@pytest.mark.parametrize("height, width", [(64, 96), (70, 101), (33, 32), (40, 9), (5, 7)])
@pytest.mark.parametrize("size, overlap", [(32, 8), (32, 7), (32, 16), (31, 15), (2, 1)])
def test_overlap_round_trip_is_lossless(make_tiler, height, width, size, overlap):
    pixels = random_pixels(height, width)
    tiler = make_tiler(pixels, **GEO)
    tiler.generate_tiles(size, overlap=overlap)
    for row, column in tiler.get_tile_coordinates:
        tile = read_image(tiler.out / f"rgba_{row}_{column}.tiff")
        part = pixels[row : row + size, column : column + size]
        np.testing.assert_array_equal(tile[: part.shape[0], : part.shape[1]], part)
    saved = Stitcher(**tiler.get_metadata).stitch(cleanup_tiles=True)
    np.testing.assert_array_equal(read_image(saved), pixels)
    with rasterio.open(saved) as image:
        assert image.transform == GEO["transform"]


@pytest.mark.parametrize(
    "length, pad_edges, expected",
    [
        (80, True, [0, 24, 48]),  # fits exactly
        (81, True, [0, 24, 48, 72]),
        (81, False, [0, 24, 48]),
        (8, True, [0]),
    ],
)
def test_overlap_tile_positions(make_tiler, length, pad_edges, expected):
    tiler = make_tiler(random_pixels(32, length))
    tiler.generate_tiles(32, pad_edges, overlap=8)
    assert tiler.get_tile_coordinates == [(0, column) for column in expected]


def test_overlap_without_padding(make_tiler, caplog):
    pixels = random_pixels(60, 83)
    tiler = make_tiler(pixels)
    tiler.generate_tiles(32, pad_edges=False, overlap=8)
    assert "last 3 column(s) and 4 row(s)" in caplog.text
    pixels[56:] = 0
    pixels[:, 80:] = 0
    np.testing.assert_array_equal(stitch(tiler), pixels)


@pytest.mark.parametrize("overlap", [8, 7])
def test_overlap_seam_is_in_the_middle(make_tiler, overlap):
    tiler = make_tiler(random_pixels(50, 50))
    tiler.generate_tiles(32, overlap=overlap)
    for value, (row, column) in enumerate(tiler.get_tile_coordinates, start=1):
        save_tiff(
            tiler.out / f"rgba_{row}_{column}.tiff", np.full((32, 32, 1), value, dtype=np.uint8)
        )
    seam = 32 - overlap + overlap // 2
    expected = np.ones((50, 50, 1), np.uint8)
    expected[:, seam:] += 1
    expected[seam:] += 2
    np.testing.assert_array_equal(stitch(tiler), expected)


@pytest.mark.parametrize("blank", [(0, 0), (0, 24), (24, 24), (48, 48)])
def test_overlap_next_to_blank_tiles(make_tiler, blank):
    row, column = blank
    pixels = random_pixels(80, 80)
    pixels[row : row + 32, column : column + 32] = 0
    tiler = make_tiler(pixels)
    tiler.generate_tiles(32, overlap=8)
    assert blank not in tiler.get_tile_coordinates
    assert len(tiler.get_tile_coordinates) == 8
    np.testing.assert_array_equal(stitch(tiler), pixels)


def test_overlap_with_blank_edges(make_tiler):
    pixels = np.zeros((80, 80, 4), np.uint8)
    pixels[32:48, 32:48] = random_pixels(16, 16)
    tiler = make_tiler(pixels)
    tiler.generate_tiles(32, overlap=8)
    assert tiler.get_tile_coordinates == [(24, 24)]
    np.testing.assert_array_equal(stitch(tiler), pixels)


@pytest.mark.parametrize("overlap", [-1, 17, 8.0, "8", None])
def test_invalid_overlap(make_tiler, tmp_path, overlap):
    with pytest.raises(ValueError, match="`overlap` value"):
        make_tiler(random_pixels()).generate_tiles(32, overlap=overlap)
    with pytest.raises(ValueError, match="`overlap` value"):
        Stitcher(tmp_path, 96, 64, 32, overlap=overlap)


def test_stitch_forgotten_overlap_keeps_tiles(make_tiler):
    tiler = make_tiler(random_pixels())
    tiler.generate_tiles(32, overlap=8)
    before = file_names(tiler.out)
    with pytest.raises(ValueError, match="doesn't fit"):
        Stitcher(tiler.out, 96, 64, 32).stitch(cleanup_tiles=True)
    assert file_names(tiler.out) == before


# ==== georeferencing ====

GEO = {"crs": "EPSG:32643", "transform": from_origin(500000, 2000000, 0.05, 0.05)}


def test_georeferencing_is_kept(make_tiler):
    tiler = make_tiler(random_pixels(70, 100), **GEO)
    tiler.generate_tiles(32)
    for row, column in tiler.get_tile_coordinates:
        with rasterio.open(tiler.out / f"rgba_{row}_{column}.tiff") as tile:
            assert tile.crs == GEO["crs"]
            assert tile.transform.almost_equals(
                GEO["transform"] @ Affine.translation(column, row), 1e-6
            )
    with rasterio.open(Stitcher(**tiler.get_metadata).stitch()) as image:
        assert image.crs == GEO["crs"]
        assert image.transform == GEO["transform"]


def test_rotated_transform_is_kept(make_tiler):
    transform = GEO["transform"] @ Affine.rotation(30)
    tiler = make_tiler(random_pixels(), crs=GEO["crs"], transform=transform)
    tiler.generate_tiles(32)
    with rasterio.open(Stitcher(**tiler.get_metadata).stitch()) as image:
        assert image.transform.almost_equals(transform, 1e-6)


def test_georeferencing_is_read_from_tiles(make_tiler):
    pixels = random_pixels(64, 96)
    pixels[:32, :64] = 255  # first tile isn't at the origin
    tiler = make_tiler(pixels, **GEO)
    tiler.generate_tiles(32)
    assert tiler.get_tile_coordinates[0] == (0, 64)
    with rasterio.open(Stitcher(tiler.out, 96, 64, 32).stitch()) as image:
        assert image.crs == GEO["crs"]
        assert image.transform.almost_equals(GEO["transform"], 1e-6)


def test_image_without_georeferencing(make_tiler, recwarn):
    tiler = make_tiler(random_pixels())
    recwarn.clear()
    tiler.generate_tiles(32)
    saved = Stitcher(**tiler.get_metadata).stitch()
    assert not [w for w in recwarn if w.category is NotGeoreferencedWarning]
    with rasterio.open(saved) as image:
        assert image.crs is None
        assert image.transform == Affine.identity()


# ==== stitching a model's output ====


@pytest.mark.parametrize(
    "bands, dtype", [(1, np.uint8), (1, np.uint16), (3, np.uint8), (5, np.float32)]
)
def test_stitch_model_output(make_tiler, bands, dtype):
    tiler = make_tiler(random_pixels(70, 100), **GEO)
    tiler.generate_tiles(32)
    expected = random_pixels(96, 128, bands, np.uint8).astype(dtype)
    for row, column in tiler.get_tile_coordinates:
        # models don't keep the georeferencing
        save_tiff(
            tiler.out / f"rgba_{row}_{column}.tiff",
            expected[row : row + 32, column : column + 32],
        )
    with rasterio.open(Stitcher(**tiler.get_metadata).stitch()) as image:
        assert image.dtypes == (np.dtype(dtype).name,) * bands
        assert image.crs == CRS.from_string(GEO["crs"])
        assert image.transform == GEO["transform"]
        np.testing.assert_array_equal(np.moveaxis(image.read(), 0, -1), expected[:70, :100])


@pytest.mark.parametrize("bands, dtype", [(1, np.uint8), (4, np.uint16)])
def test_stitch_mixed_tiles(make_tiler, bands, dtype):
    tiler = make_tiler(random_pixels())
    tiler.generate_tiles(32)
    save_tiff(tiler.out / "rgba_32_64.tiff", random_pixels(32, 32, bands, dtype))
    before = file_names(tiler.out)
    with pytest.raises(ValueError, match="All must be the same"):
        Stitcher(**tiler.get_metadata).stitch(cleanup_tiles=True)
    assert file_names(tiler.out) == before


# ==== Tiler input and output ====


@pytest.mark.parametrize("name", ["image.tif", "image.tiff", "image.TIF", "image.TIFF"])
def test_tiff_suffixes(make_tiler, name):
    tiler = make_tiler(random_pixels(), name)
    assert (tiler.width, tiler.height) == (96, 64)


def test_string_paths(tmp_path):
    path = save_tiff(tmp_path / "image.tif", random_pixels())
    tiler = Tiler(str(path), str(tmp_path / "tiles"))
    tiler.generate_tiles(32)
    metadata = tiler.get_metadata
    metadata["tiles_folder_path"] = str(metadata["tiles_folder_path"])
    Stitcher(**metadata).stitch()
    assert len(list(tiler.out.glob("*_stitched.tiff"))) == 1


def test_missing_image(tmp_path):
    with pytest.raises(ValueError, match="doesn't exist"):
        Tiler(tmp_path / "missing.tif")


def test_wrong_suffix(tmp_path):
    (tmp_path / "image.png").touch()
    with pytest.raises(ValueError, match="isn't a TIFF"):
        Tiler(tmp_path / "image.png")


def test_corrupt_image(tmp_path):
    (tmp_path / "image.tif").write_text("not a TIFF")
    with pytest.raises(ValueError, match="Failed to open"):
        Tiler(tmp_path / "image.tif")


@pytest.mark.parametrize("bands, dtype", [(1, np.uint8), (5, np.uint8), (4, np.uint16)])
def test_unsupported_bands(make_tiler, bands, dtype):
    with pytest.raises(ValueError, match=rf"has {bands} band\(s\) of type {dtype.__name__}"):
        make_tiler(random_pixels(bands=bands, dtype=dtype))


@pytest.mark.parametrize("size", [0, -1, 32.0, "32", None])
def test_invalid_tile_dimensions(make_tiler, size):
    with pytest.raises(ValueError, match="tile_dimensions"):
        make_tiler(random_pixels()).generate_tiles(size)


def test_output_folder_is_created(tmp_path):
    out = tmp_path / "a" / "b"
    Tiler(save_tiff(tmp_path / "image.tif", random_pixels()), out).generate_tiles(32)
    assert len(file_names(out)) == 6


def test_existing_tiles_are_never_mixed(make_tiler):
    tiler = make_tiler(random_pixels())
    tiler.generate_tiles(32)
    before = file_names(tiler.out)
    with pytest.raises(FileExistsError, match="already has tiles"):
        tiler.generate_tiles(16)
    assert file_names(tiler.out) == before
    assert tiler.get_metadata["tiles_size"] == 32


def test_other_files_are_ignored(make_tiler):
    tiler = make_tiler(random_pixels())
    tiler.out.mkdir()
    others = ["r_0_0.tiff", "rgba_0_0.tiff.bak", "rgba_x_y.tiff", "river.tiff"]
    for name in others:
        (tiler.out / name).write_text("mine")
    tiler.generate_tiles(32)
    assert len(tiler.get_tile_coordinates) == 6
    stitch(tiler, cleanup_tiles=True)
    assert [name for name in file_names(tiler.out) if not name.endswith("_stitched.tiff")] == others
    assert all((tiler.out / name).read_text() == "mine" for name in others)


def test_metadata(make_tiler):
    tiler = make_tiler(random_pixels(70, 100))
    with pytest.raises(RuntimeError, match="generate_tiles"):
        _ = tiler.get_metadata
    tiler.generate_tiles(32)
    assert tiler.get_metadata == {
        "tiles_folder_path": tiler.out,
        "orthomosaic_channel_width": 100,
        "orthomosaic_channel_height": 70,
        "tiles_size": 32,
        "crs": None,
        "transform": Affine.identity(),
        "overlap": 0,
    }


# ==== Stitcher input and output ====


def test_stitch_keeps_tiles_by_default(make_tiler):
    tiler = make_tiler(random_pixels())
    tiler.generate_tiles(32)
    stitch(tiler)
    assert len(tiler.get_tile_coordinates) == 6


def test_stitch_cleanup(make_tiler):
    pixels = random_pixels()
    tiler = make_tiler(pixels)
    tiler.generate_tiles(32)
    stitcher = Stitcher(**tiler.get_metadata)
    stitcher.stitch(cleanup_tiles=True)
    (saved,) = tiler.out.iterdir()
    np.testing.assert_array_equal(read_image(saved), pixels)
    with pytest.raises(ValueError, match="No tiles found"):
        stitcher.stitch()


def test_stitch_full_disk_keeps_tiles(make_tiler, monkeypatch):
    tiler = make_tiler(random_pixels(600, 600))
    tiler.generate_tiles(200)
    before = file_names(tiler.out)
    write = Stitcher._write

    def write_on_full_disk(self, save_path, coordinates):
        write(self, save_path, coordinates)
        with save_path.open("r+b") as file:
            file.truncate(save_path.stat().st_size // 2)

    monkeypatch.setattr(Stitcher, "_write", write_on_full_disk)
    with pytest.raises(OSError):
        Stitcher(**tiler.get_metadata).stitch(cleanup_tiles=True)
    assert file_names(tiler.out) == before


def test_stitch_lost_pixels_keep_tiles(make_tiler, monkeypatch):
    tiler = make_tiler(random_pixels())
    tiler.generate_tiles(32)
    before = file_names(tiler.out)
    write = Stitcher._write
    monkeypatch.setattr(
        Stitcher, "_write", lambda self, path, coordinates: write(self, path, coordinates[:-1])
    )
    with pytest.raises(OSError, match="Is the disk full"):
        Stitcher(**tiler.get_metadata).stitch(cleanup_tiles=True)
    assert file_names(tiler.out) == before


def test_stitch_missing_tile_is_transparent(make_tiler):
    pixels = random_pixels()
    tiler = make_tiler(pixels)
    tiler.generate_tiles(32)
    (tiler.out / "rgba_32_64.tiff").unlink()
    pixels[32:, 64:] = 0
    np.testing.assert_array_equal(stitch(tiler), pixels)


@pytest.mark.parametrize(
    "wrong",
    [
        {"tiles_size": 16},
        {"overlap": 8},
        {"orthomosaic_channel_width": 40, "orthomosaic_channel_height": 9},
    ],
)
def test_stitch_mismatched_metadata_keeps_tiles(make_tiler, wrong):
    tiler = make_tiler(random_pixels())
    tiler.generate_tiles(32)
    before = file_names(tiler.out)
    with pytest.raises(ValueError, match="doesn't fit"):
        Stitcher(**{**tiler.get_metadata, **wrong}).stitch(cleanup_tiles=True)
    assert file_names(tiler.out) == before


def test_stitcher_missing_folder(tmp_path):
    with pytest.raises(ValueError, match="doesn't exist"):
        Stitcher(tmp_path / "missing", 96, 64, 32)


def test_stitcher_folder_without_tiles(tmp_path):
    (tmp_path / "notes.txt").touch()
    with pytest.raises(ValueError, match="No tiles found"):
        Stitcher(tmp_path, 96, 64, 32).stitch()
    assert file_names(tmp_path) == ["notes.txt"]


@pytest.mark.parametrize(
    "name", ["orthomosaic_channel_width", "orthomosaic_channel_height", "tiles_size"]
)
@pytest.mark.parametrize("value", [0, -5, 32.0, None])
def test_stitcher_invalid_sizes(tmp_path, name, value):
    sizes = {"orthomosaic_channel_width": 96, "orthomosaic_channel_height": 64, "tiles_size": 32}
    with pytest.raises(ValueError, match=name):
        Stitcher(tmp_path, **{**sizes, name: value})
