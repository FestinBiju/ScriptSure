"""Only accepted source geometry and manual masks enter the opaque renderer."""

import base64
from io import BytesIO

from PIL import Image, ImageDraw

from ..geometry import validated_polygon


def render_masks(image, proposals, manual_polygons=()):
    mask = Image.new("L", image.size, 0)
    draw = ImageDraw.Draw(mask)
    polygons = [
        polygon for item in proposals if item.state == "accepted" for polygon in item.polygons
    ] + list(manual_polygons)
    for polygon in polygons:
        points = validated_polygon(polygon, image.size)
        if (
            (points < 0).any()
            or (points[:, 0] >= image.width).any()
            or (points[:, 1] >= image.height).any()
        ):
            raise ValueError("A committed mask exceeds the source bounds")
        draw.polygon([tuple(point) for point in polygon], fill=255)
    output = image.copy().convert("RGB")
    output.paste((0, 0, 0), mask=mask)
    output = Image.frombytes("RGB", output.size, output.tobytes())
    buffer = BytesIO()
    output.save(buffer, "PNG")
    return output, base64.b64encode(buffer.getvalue()).decode("ascii")
