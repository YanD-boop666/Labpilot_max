"""Create deterministic illustrative PNG assets without third-party packages."""

from pathlib import Path
import struct
import zlib


HERE = Path(__file__).resolve().parent


def save_png(path: Path, width: int, height: int, pixels: bytearray) -> None:
    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)

    rows = b"".join(b"\x00" + pixels[y * width * 3:(y + 1) * width * 3] for y in range(height))
    path.write_bytes(
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(rows, 9))
        + chunk(b"IEND", b"")
    )


def canvas(width: int, height: int, color: tuple[int, int, int]) -> bytearray:
    return bytearray(bytes(color) * width * height)


def pixel(data: bytearray, width: int, height: int, x: int, y: int, color: tuple[int, int, int]) -> None:
    if 0 <= x < width and 0 <= y < height:
        offset = (y * width + x) * 3
        data[offset:offset + 3] = bytes(color)


def line(data: bytearray, width: int, height: int, a: tuple[int, int], b: tuple[int, int], color: tuple[int, int, int], thickness: int = 1) -> None:
    steps = max(abs(b[0] - a[0]), abs(b[1] - a[1]), 1)
    for step in range(steps + 1):
        x = round(a[0] + (b[0] - a[0]) * step / steps)
        y = round(a[1] + (b[1] - a[1]) * step / steps)
        for dy in range(-thickness // 2, thickness // 2 + 1):
            for dx in range(-thickness // 2, thickness // 2 + 1):
                pixel(data, width, height, x + dx, y + dy, color)


def draw_document(data: bytearray, width: int, height: int, corners: list[tuple[int, int]]) -> None:
    top_left, top_right, bottom_right, bottom_left = corners
    for y in range(height):
        intersections = []
        for a, b in zip(corners, corners[1:] + corners[:1]):
            if min(a[1], b[1]) <= y < max(a[1], b[1]) and a[1] != b[1]:
                intersections.append(a[0] + (y - a[1]) * (b[0] - a[0]) / (b[1] - a[1]))
        if len(intersections) >= 2:
            left, right = sorted(intersections)[:1][0], sorted(intersections)[-1]
            for x in range(max(0, int(left)), min(width, int(right) + 1)):
                pixel(data, width, height, x, y, (246, 250, 255))
    for a, b in zip(corners, corners[1:] + corners[:1]):
        line(data, width, height, a, b, (46, 103, 206), 3)
    for fraction in (0.16, 0.28, 0.42, 0.55, 0.68, 0.81):
        left = (round(top_left[0] * (1 - fraction) + bottom_left[0] * fraction), round(top_left[1] * (1 - fraction) + bottom_left[1] * fraction))
        right = (round(top_right[0] * (1 - fraction) + bottom_right[0] * fraction), round(top_right[1] * (1 - fraction) + bottom_right[1] * fraction))
        margin = 0.08 if fraction != 0.16 else 0.22
        a = (round(left[0] * (1 - margin) + right[0] * margin), round(left[1] * (1 - margin) + right[1] * margin))
        b = (round(left[0] * margin + right[0] * (1 - margin)), round(left[1] * margin + right[1] * (1 - margin)))
        line(data, width, height, a, b, (131, 161, 201), 2)
    for corner in corners:
        for dy in range(-4, 5):
            for dx in range(-4, 5):
                if dx * dx + dy * dy <= 16:
                    pixel(data, width, height, corner[0] + dx, corner[1] + dy, (226, 93, 75))


if __name__ == "__main__":
    original = canvas(360, 260, (31, 47, 74))
    draw_document(original, 360, 260, [(42, 28), (318, 42), (300, 236), (58, 220)])
    save_png(HERE / "demo_input.png", 360, 260, original)

    preview = canvas(480, 320, (238, 244, 251))
    draw_document(preview, 480, 320, [(2, 2), (477, 2), (477, 317), (2, 317)])
    save_png(HERE / "demo_result_preview.png", 480, 320, preview)
