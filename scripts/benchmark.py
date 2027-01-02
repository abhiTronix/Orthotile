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

Compares Orthotile with SAHI (https://github.com/obss/sahi) at cutting a GeoTIFF into tiles.

    python -m pip install orthotile sahi
    python scripts/benchmark.py 10000 20000

The numbers are image sizes in pixels. Runs on Linux and macOS. An image of 20000x20000 pixels needs
about 5 GB in the temporary folder, which is emptied afterwards. Set `TMPDIR` to use another folder.
"""

# import the necessary packages
import json
import resource
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from statistics import median

import numpy as np
import rasterio
from rasterio.transform import from_origin

TILE, OVERLAPS, RUNS = 512, (0, 64), 3


def make_image(path: Path, size: int) -> None:
    """Saves an RGB GeoTIFF with random pixels."""
    rng = np.random.default_rng(0)
    with rasterio.open(
        path,
        "w",
        driver="GTiff",
        width=size,
        height=size,
        count=3,
        dtype="uint8",
        tiled=True,
        blockxsize=512,
        blockysize=512,
        crs="EPSG:32643",
        transform=from_origin(500000, 2000000, 0.05, 0.05),
    ) as image:
        for row in range(0, size, 1000):
            rows = min(1000, size - row)
            pixels = rng.integers(0, 200, (3, rows, size), dtype=np.uint8)
            image.write(pixels, window=((row, row + rows), (0, size)))


def run(task: str, image: str, size: int, overlap: int, out: str) -> dict:
    """Runs one task in this process and returns its time, peak memory and output size."""
    if task == "sahi":
        from sahi.slicing import slice_image
    elif task != "image":
        import orthotile

    start = time.perf_counter()
    if task == "sahi":
        slice_image(
            image,
            output_file_name="tile",
            output_dir=out,
            slice_height=TILE,
            slice_width=TILE,
            overlap_height_ratio=overlap / TILE,
            overlap_width_ratio=overlap / TILE,
            out_ext=".tiff",
        )
    elif task == "image":
        make_image(Path(image), size)
    elif task == "tile":
        orthotile.Tiler(image, out).generate_tiles(TILE, overlap=overlap)
    else:
        orthotile.Stitcher(out, size, size, TILE, overlap=overlap).stitch()
    seconds = time.perf_counter() - start

    # macOS reports bytes, Linux reports units of 1024 bytes
    unit = 1 if sys.platform == "darwin" else 1024
    files = list(Path(out).glob("*_stitched.tiff" if task == "stitch" else "*.tiff"))
    return {
        "seconds": seconds,
        "peak": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * unit / 1e6,
        "files": len(files),
        "size": sum(file.stat().st_size for file in files) / 1e6,
    }


def run_in_process(*arguments: str | Path | int) -> dict:
    """Runs one task in a new process, because peak memory can't be reset."""
    output = subprocess.run(
        [sys.executable, __file__, "--run", *map(str, arguments)],
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
    ).stdout
    return json.loads(output.splitlines()[-1])


def main() -> None:
    """Measures all tasks and prints the medians as a table."""
    print("| Image | Overlap | Task | Peak memory | Time | Files | Size on disk |")
    print("|---|---|---|---|---|---|---|")
    for size in map(int, sys.argv[1:] or ["10000"]):
        with tempfile.TemporaryDirectory() as folder:
            image = Path(folder) / "image.tif"
            # not in this process: on Linux, new processes start with the peak memory of their parent
            run_in_process("image", image, size, 0, folder)
            for overlap in OVERLAPS:
                results = {"sahi": [], "tile": [], "stitch": []}
                for _ in range(RUNS):
                    with tempfile.TemporaryDirectory(dir=folder) as out:
                        for task, values in results.items():
                            tiles = f"{out}/{'sahi' if task == 'sahi' else 'orthotile'}"
                            values.append(run_in_process(task, image, size, overlap, tiles))
                for task, values in results.items():
                    peak, seconds = (median(v[key] for v in values) for key in ("peak", "seconds"))
                    print(
                        f"| {size}x{size} | {overlap} | {task} | {peak:.0f} MB | {seconds:.1f} s "
                        f"| {values[0]['files']} | {values[0]['size']:.0f} MB |",
                        flush=True,
                    )


if __name__ == "__main__":
    if sys.argv[1:2] == ["--run"]:
        task, image, size, overlap, out = sys.argv[2:]
        print(json.dumps(run(task, image, int(size), int(overlap), out)))
    else:
        main()
