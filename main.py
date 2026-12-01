#!/usr/bin/env python3
"""Tiny Robot Coffee Buddy Art Jam — entry program.

Writes one AI-generated picture of a tiny robot buddy holding a cup of
coffee to /output/entry.png.

The shipped picture (robot.jpg, 1024x1024 JPEG, under 1 MiB) is copied
byte for byte. The program validates the gate caps first, cleans only the
contents of /output (never the folder itself), then verifies the written
output matches the shipped image byte for byte and in dimensions.

Standard library only. No network. Deterministic.
"""

import hashlib
import os
import shutil
import struct
import sys

MAX_BYTES = 1_048_576
MAX_DIMENSION = 1024
OUTPUT_DIR = "/output"
OUTPUT_NAME = "entry.png"

SOURCE_NAME = "robot.jpg"


def source_path():
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), SOURCE_NAME)


def jpeg_dimensions(data):
    """Return (width, height) of a baseline/progressive JPEG, stdlib only."""
    if len(data) < 4 or data[0:2] != b"\xff\xd8":
        raise ValueError("not a JPEG (missing SOI marker)")
    pos = 2
    while pos + 1 < len(data):
        if data[pos] != 0xFF:
            raise ValueError("bad JPEG marker at offset %d" % pos)
        marker = data[pos + 1]
        # Standalone markers carry no length field.
        if marker in (0xD8, 0xD9) or 0xD0 <= marker <= 0xD7:
            pos += 2
            continue
        if pos + 4 > len(data):
            raise ValueError("truncated JPEG segment")
        length = struct.unpack(">H", data[pos + 2:pos + 4])[0]
        if length < 2 or pos + 2 + length > len(data):
            raise ValueError("truncated JPEG segment")
        if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7,
                      0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
            if length < 7:
                raise ValueError("short JPEG frame header")
            height, width = struct.unpack(">HH", data[pos + 5:pos + 9])
            return width, height
        pos += 2 + length
    raise ValueError("no JPEG frame header found")


def png_dimensions(data):
    """Return (width, height) of a PNG, stdlib only."""
    if len(data) < 24 or data[0:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("not a PNG (missing signature)")
    if data[12:16] != b"IHDR":
        raise ValueError("not a PNG (missing IHDR)")
    width, height = struct.unpack(">II", data[16:24])
    return width, height


def image_dimensions(data):
    if data[0:2] == b"\xff\xd8":
        return jpeg_dimensions(data)
    if data[0:8] == b"\x89PNG\r\n\x1a\n":
        return png_dimensions(data)
    raise ValueError("shipped image is neither JPEG nor PNG")


def clean_output_dir(path):
    """Remove only the contents of the output folder, never the folder."""
    os.makedirs(path, exist_ok=True)
    for name in os.listdir(path):
        target = os.path.join(path, name)
        if os.path.islink(target) or os.path.isfile(target):
            os.unlink(target)
        elif os.path.isdir(target):
            shutil.rmtree(target)


def main():
    src = source_path()
    with open(src, "rb") as handle:
        data = handle.read()

    if len(data) > MAX_BYTES:
        print("error: shipped image is %d bytes, over the 1 MiB cap"
              % len(data), file=sys.stderr)
        return 1

    width, height = image_dimensions(data)
    if width > MAX_DIMENSION or height > MAX_DIMENSION:
        print("error: shipped image is %dx%d, over the 1024x1024 cap"
              % (width, height), file=sys.stderr)
        return 1
    if width != height:
        print("error: shipped image is %dx%d, must be square"
              % (width, height), file=sys.stderr)
        return 1

    source_sha256 = hashlib.sha256(data).hexdigest()

    clean_output_dir(OUTPUT_DIR)

    out_path = os.path.join(OUTPUT_DIR, OUTPUT_NAME)
    with open(out_path, "wb") as handle:
        handle.write(data)
        handle.flush()
        os.fsync(handle.fileno())

    with open(out_path, "rb") as handle:
        written = handle.read()

    written_size = os.path.getsize(out_path)
    if written_size != len(data):
        print("error: output size on disk %d != source size %d"
              % (written_size, len(data)), file=sys.stderr)
        return 1
    if written[:8] != data[:8]:
        print("error: output header does not match the shipped image",
              file=sys.stderr)
        return 1

    written_sha256 = hashlib.sha256(written).hexdigest()
    if written_sha256 != source_sha256:
        print("error: output sha256 %s != source sha256 %s"
              % (written_sha256, source_sha256), file=sys.stderr)
        return 1

    out_width, out_height = image_dimensions(written)
    if (out_width, out_height) != (width, height):
        print("error: output dimensions %dx%d != source dimensions %dx%d"
              % (out_width, out_height, width, height), file=sys.stderr)
        return 1

    print("entry.png written: %dx%d, %d bytes, sha256 %s"
          % (out_width, out_height, len(written), written_sha256))
    return 0


if __name__ == "__main__":
    sys.exit(main())
