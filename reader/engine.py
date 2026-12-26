"""Reads text from a picture with the PP-OCR models, which are packaged with rapidocr.
Nothing leaves the machine and nothing is downloaded."""

import os
import time
from functools import cache
from importlib.metadata import version

import cv2
import numpy as np

from .extract import extract

ENGINE = "rapidocr/PP-OCRv6"
LONGEST_SIDE = 2200


class Unreadable(Exception):
    """The file is not a picture that can be read. Trying again would not help."""


@cache
def _engine():
    os.environ["ORT_DISABLE_TELEMETRY"] = "1"  # onnxruntime would report its use to Microsoft
    from rapidocr import RapidOCR

    return RapidOCR()


def judge(grey):
    """Simple quality figures. The limits are first guesses and need testing on real photos."""
    sharpness = float(cv2.Laplacian(grey, cv2.CV_64F).var())
    brightness, contrast = float(grey.mean()), float(grey.std())
    problems = []
    if sharpness < 40:
        problems.append("blurred")
    if brightness < 45:
        problems.append("dark")
    if brightness > 235:
        problems.append("overexposed")
    if min(grey.shape) < 400:
        problems.append("small")
    return {"sharpness": round(sharpness, 1), "brightness": round(brightness, 1), "contrast": round(contrast, 1),
            "problems": problems}


def improve(image, quality):
    """Even out a dark or flat picture. A good one is left alone."""
    if quality["contrast"] >= 30 and "dark" not in quality["problems"]:
        return image
    lightness, a, b = cv2.split(cv2.cvtColor(image, cv2.COLOR_BGR2LAB))
    lightness = cv2.createCLAHE(clipLimit=2.5, tileGridSize=(8, 8)).apply(lightness)
    return cv2.cvtColor(cv2.merge((lightness, a, b)), cv2.COLOR_LAB2BGR)


def read_lines(image):
    result = _engine()(image)
    if result.boxes is None:
        return []
    return [{"text": text, "confidence": round(float(score), 3), "box": [[round(float(x), 1), round(float(y), 1)] for x, y in box]}
            for box, text, score in zip(result.boxes, result.txts, result.scores)]


def weight(lines):
    return sum(line["confidence"] * len(line["text"]) for line in lines)


def upright(image):
    """Text that runs down the picture gives tall boxes: turn it, and keep the better reading."""
    lines = read_lines(image)
    tall = sum(1 for l in lines if abs(l["box"][1][0] - l["box"][0][0]) < abs(l["box"][3][1] - l["box"][0][1]) * 0.8
               and len(l["text"]) > 2)
    turned = 0
    if not lines or tall > len(lines) / 2:
        for turn, code in ((90, cv2.ROTATE_90_CLOCKWISE), (270, cv2.ROTATE_90_COUNTERCLOCKWISE)):
            other = read_lines(cv2.rotate(image, code))
            if weight(other) > weight(lines) * 1.1:
                lines, turned = other, turn
    return lines, turned


def read_picture(data, layout):
    """Everything about one photo, as the JSON the backend stores."""
    started = time.monotonic()
    image = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
    if image is None:
        raise Unreadable("not a picture")
    longest = max(image.shape[:2])
    if longest > LONGEST_SIDE:
        scale = LONGEST_SIDE / longest
        image = cv2.resize(image, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    quality = judge(cv2.cvtColor(image, cv2.COLOR_BGR2GRAY))
    lines, quality["turned"] = upright(improve(image, quality))
    return {
        "engine": ENGINE,
        "engine_version": version("rapidocr"),
        "quality": quality,
        "lines": lines,
        "fields": extract(lines, layout),
        "seconds": round(time.monotonic() - started, 2),
    }
