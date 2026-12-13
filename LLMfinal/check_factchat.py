"""Verify the real image-analysis adapter with a generated, non-personal image."""

import io
import json
import os
import sys
from urllib.error import HTTPError

from PIL import Image, ImageDraw

from search_engine import visual_configured, visual_metadata


def report_http_error(error):
    model = os.environ["CAPTURE_VLM_MODEL"]
    print(f"FactChat returned HTTP {error.code} for model {model}.")
    try:
        with error:
            body = json.loads(error.read(16384))
    except (OSError, ValueError):
        return
    if not isinstance(body, dict):
        return
    detail = body.get("detail") or body.get("error") or body
    if isinstance(detail, dict):
        detail = detail.get("message")
    if isinstance(detail, str):
        key = os.getenv("CAPTURE_API_KEY")
        if key:
            detail = detail.replace(key, "[redacted]")
        detail = "".join(char for char in detail if char.isprintable())
        if detail.strip():
            print(f"FactChat response: {detail.strip()[:500]}")


def main():
    if not visual_configured():
        print("FactChat model configuration is missing.")
        return 1
    image = Image.new("RGB", (400, 300), "white")
    ImageDraw.Draw(image).rectangle((90, 65, 310, 235), fill="#2255ff")
    buffer = io.BytesIO()
    image.save(buffer, "JPEG")
    try:
        result = visual_metadata(buffer.getvalue(), "")
    except HTTPError as error:
        report_http_error(error)
        return 1
    except (OSError, ValueError, KeyError, IndexError, TypeError, AttributeError):
        print("Could not get a structured image analysis response from FactChat.")
        return 1
    tags = result.get("tags")
    if not isinstance(tags, list) or not any(isinstance(tag, str) and tag.strip() for tag in tags):
        print("FactChat returned no image tags.")
        return 1
    print("FactChat accepted the test image and returned image tags.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
