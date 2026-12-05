from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from metric.geometry import project

REFERENCE_MM = ((0, 0), (100, 0), (100, 60), (0, 60))
INTERIOR_MM = ((35, 20), (65, 20), (65, 40), (35, 40))
PHOTO_REFERENCE = ((299, 208), (1083, 135), (1191, 736), (346, 847))
SAMPLE_IMAGE = Path(__file__).parent / "assets" / "calibration-bench.jpg"
FRONT_FACING_IMAGE = SAMPLE_IMAGE.with_name("front-facing-bench.jpg")


def synthetic_transform():
    return cv2.getPerspectiveTransform(np.float32(REFERENCE_MM), np.float32(PHOTO_REFERENCE))


def synthetic_points(points):
    return project(synthetic_transform(), points).tolist()


def font(size):
    for family in ("DejaVuSansMono.ttf", "C:/Windows/Fonts/consola.ttf"):
        try:
            return ImageFont.truetype(family, size)
        except OSError:
            continue
    return ImageFont.load_default(size=size)


def drafting_grid(width, height, spacing, rng):
    y, x = np.indices((height, width), dtype=np.float32)
    light = np.exp(
        -(((x - width * 0.38) / (width * 0.53)) ** 2) - ((y - height * 0.37) / (height * 0.57)) ** 2
    )
    grain = rng.normal(0, 1.65, (height, width))
    major = ((x % (spacing * 5) == 0) | (y % (spacing * 5) == 0)) * 6
    minor = ((x % spacing == 0) | (y % spacing == 0)) * 2
    intensity = light * 21 + grain + major + minor
    return np.uint8(np.clip(np.array([17, 26, 34]) + intensity[:, :, None], 0, 255))


def board_art(rng):
    height, width = 601, 1001
    board = drafting_grid(width, height, 20, rng)
    image = Image.fromarray(board)
    draw = ImageDraw.Draw(image)
    draw.rectangle((4, 4, width - 5, height - 5), outline=(79, 104, 119), width=2)
    draw.rectangle((14, 14, width - 15, height - 15), outline=(45, 70, 87), width=1)
    for x in range(20, width - 18, 10):
        length = 13 if x % 100 == 0 else 6
        draw.line((x, 17, x, 17 + length), fill=(99, 121, 132))
        if x % 100 == 0 and x < width - 80:
            draw.text((x - 8, 34), str(x // 10), font=font(12), fill=(119, 142, 151))
    for y in range(20, height - 18, 10):
        length = 13 if y % 100 == 0 else 6
        draw.line((17, y, 17 + length, y), fill=(99, 121, 132))
        if y % 100 == 0:
            draw.text((36, y - 7), str(y // 10), font=font(12), fill=(119, 142, 151))
    draw.text((47, 74), "REFERENCE  /  R01", font=font(16), fill=(165, 187, 194))
    draw.text((47, 98), "100 × 60 MM   •   PLANAR", font=font(12), fill=(119, 142, 151))
    draw.text((694, 552), "METRIC   /   TEST BENCH", font=font(15), fill=(138, 161, 170))
    draw.line((46, 544, 188, 544), fill=(107, 138, 150), width=1)
    for index in range(8):
        x = 48 + index * 16
        draw.rectangle((x, 551, x + 7, 559), fill=(100 + index * 9, 130 + index * 7, 145 + index * 6))
    for x, y in ((27, 27), (974, 27), (974, 574), (27, 574)):
        draw.line((x - 9, y, x + 9, y), fill=(160, 181, 190))
        draw.line((x, y - 9, x, y + 9), fill=(160, 181, 190))

    base = np.array(image)
    outline = Image.new("L", (width, height))
    shape = ImageDraw.Draw(outline)
    shape.rounded_rectangle((227, 119, 773, 481), radius=37, fill=255)
    for x, y in ((267, 159), (733, 159), (733, 441), (267, 441)):
        shape.ellipse((x - 14, y - 14, x + 14, y + 14), fill=0)
    mask = np.array(outline)
    shift = np.float32([[1, 0, 13], [0, 1, 18]])
    shadow = cv2.GaussianBlur(cv2.warpAffine(mask, shift, (width, height)), (0, 0), 12)
    base = np.uint8(base * (1 - 0.68 * shadow[:, :, None] / 255))
    y, x = np.indices((height, width), dtype=np.float32)
    sheen = (
        np.sin(x * 0.015 + y * 0.012) * 13
        + np.sin(x * 0.008 - y * 0.005) * 20
        + rng.normal(0, 1.6, (height, width))
        + rng.normal(0, 2.5, (height, 1))
    )
    distance = cv2.distanceTransform(mask, cv2.DIST_L2, 5)
    bevel = np.where(distance < 6, np.where(y < 300, 30, -36), 0)
    metal = np.clip(np.array([150, 158, 158]) + (sheen + bevel)[:, :, None], 0, 255)
    dark_trough = (x > 347) & (x < 653) & (y > 197) & (y < 403)
    metal[dark_trough] *= 0.73
    base[mask > 0] = metal[mask > 0]
    image = Image.fromarray(base)
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((232, 124, 768, 476), radius=33, outline=(176, 184, 183))
    draw.rounded_rectangle((347, 197, 653, 403), radius=11, outline=(80, 95, 98), width=3)
    draw.rounded_rectangle((352, 202, 648, 398), radius=8, outline=(157, 167, 168))
    for x, y in ((267, 159), (733, 159), (733, 441), (267, 441)):
        draw.ellipse((x - 20, y - 20, x + 20, y + 20), outline=(92, 103, 101), width=3)
        draw.arc((x - 18, y - 18, x + 18, y + 18), 207, 350, fill=(202, 205, 200), width=2)
        draw.ellipse((x - 13, y - 13, x + 13, y + 13), fill=(22, 32, 38))
        draw.arc((x - 11, y - 11, x + 11, y + 11), 0, 140, fill=(74, 95, 101), width=2)
    draw.text((367, 430), "AL–06   /   MACHINED COUPON", font=font(12), fill=(76, 86, 89))
    return np.array(image)


def generate_photo(path=SAMPLE_IMAGE):
    rng = np.random.default_rng(180)
    width, height = 1440, 1000
    background = drafting_grid(width, height, 40, rng)
    image = Image.fromarray(background)
    draw = ImageDraw.Draw(image)
    draw.rectangle((26, 26, width - 27, height - 27), outline=(49, 65, 75), width=1)
    draw.text((51, 53), "CALIBRATION BENCH", font=font(20), fill=(106, 130, 143))
    draw.text((51, 81), "PLANAR METROLOGY  /  SPECIMEN 06", font=font(12), fill=(82, 103, 118))
    draw.text((51, 934), "M–01", font=font(15), fill=(104, 130, 143))
    draw.text((1150, 936), "SYNTHETIC REFERENCE SCENE", font=font(12), fill=(80, 101, 114))
    for x in range(280, 1200, 40):
        tick = 15 if x % 200 == 0 else 8
        draw.line((x, 949 - tick, x, 949), fill=(75, 96, 106))
    background = np.array(image)
    matrix = synthetic_transform() @ np.diag([0.1, 0.1, 1])
    board = board_art(rng)
    mask = np.full(board.shape[:2], 255, dtype=np.uint8)
    shadow = cv2.warpPerspective(
        mask, np.array([[1, 0, 14], [0, 1, 24], [0, 0, 1]]) @ matrix, (width, height)
    )
    shadow = cv2.GaussianBlur(shadow, (0, 0), 19)
    background = np.uint8(background * (1 - 0.77 * shadow[:, :, None] / 255))
    overlay = cv2.warpPerspective(board, matrix, (width, height), borderMode=cv2.BORDER_REPLICATE)
    alpha = cv2.warpPerspective(mask, matrix, (width, height)).astype(np.float32)[:, :, None] / 255
    composed = np.uint8(background * (1 - alpha) + overlay * alpha)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(composed).save(path, quality=94, subsampling=0)
    return path


def generate_front_facing(path=FRONT_FACING_IMAGE):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    pixels = board_art(np.random.default_rng(42))
    Image.fromarray(pixels).save(path, quality=94, subsampling=0)
    return path
