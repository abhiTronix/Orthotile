# Install

```
python -m pip install orthotile
```

Orthotile requires Python 3.12 or newer. You don't need to install GDAL: it comes with the [rasterio](<https://rasterio.readthedocs.io>) wheels on these platforms.

| Platform | Architectures | Requires |
| --- | --- | --- |
| Linux | x86\_64, aarch64 | glibc 2.28 or newer (Debian 10+, Ubuntu 20.04+, RHEL 8+) |
| macOS | arm64, x86\_64 | macOS 15 or newer |
| Windows | amd64, arm64 |  |

## Troubleshooting

### `libexpat.so.1: cannot open shared object file`

Minimal Linux images such as `python:3.14-slim` don't have this library. Install it first:

```
apt-get update && apt-get install -y libexpat1
```

### No matching distribution on Alpine

There are no rasterio wheels for Alpine and other musl-based Linux distributions. Use a Debian-based image, or [build rasterio](<https://rasterio.readthedocs.io/en/stable/installation.html>) against your own GDAL.

## Next step

Cut, mask and stitch a sample image in the [quick start](<https://abhitronix.github.io/Orthotile/latest/quick-start/index.md>).
