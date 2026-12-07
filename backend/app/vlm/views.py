"""Bounded views with explicit normalized-to-source mapping."""

import math
from dataclasses import dataclass

from PIL import Image

from ..geometry import Transform


def rectangle(box):
    x0, y0, x1, y1 = box
    return [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]


def bounds(polygon):
    xs, ys = zip(*polygon, strict=True)
    return min(xs), min(ys), max(xs), max(ys)


def pixel_box(polygon, size):
    x0, y0, x1, y1 = bounds(polygon)
    return [
        max(0, math.floor(x0)),
        max(0, math.floor(y0)),
        min(size[0] - 1, math.ceil(x1)),
        min(size[1] - 1, math.ceil(y1)),
    ]


@dataclass
class View:
    id: str
    image: Image.Image
    source_box: tuple[int, int, int, int]  # Exclusive right/bottom crop edges.
    to_source: Transform

    def map_box(self, normalized):
        w, h = self.image.size
        x0, y0, x1, y1 = normalized
        points = rectangle(
            [x0 * (w - 1) / 1000, y0 * (h - 1) / 1000, x1 * (w - 1) / 1000, y1 * (h - 1) / 1000]
        )
        return self.to_source.map(points)


def view_for(image, box, id, max_side=1280):
    x0, y0, x1, y1 = map(int, box)
    if not (0 <= x0 < x1 <= image.width and 0 <= y0 < y1 <= image.height):
        raise ValueError("Invalid source crop")
    crop = image.crop((x0, y0, x1, y1))
    original_size = crop.size
    crop.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
    sx = (original_size[0] - 1) / max(1, crop.width - 1)
    sy = (original_size[1] - 1) / max(1, crop.height - 1)
    transform = Transform(((max(sx, 1e-6), 0, x0), (0, max(sy, 1e-6), y0), (0, 0, 1)))
    return View(id, crop, (x0, y0, x1, y1), transform)


def plan_views(image, settings):
    boxes = [(0, 0, image.width, image.height)]
    if max(image.size) > settings.vlm_detail_trigger:
        side, overlap = settings.vlm_tile_side, settings.vlm_tile_overlap

        def positions(length):
            starts = list(range(0, max(1, length - side + 1), side - overlap))
            last = max(0, length - side)
            return starts if starts[-1] == last else starts + [last]

        boxes += [
            (x, y, min(image.width, x + side), min(image.height, y + side))
            for y in positions(image.height)
            for x in positions(image.width)
        ]
    boxes = list(dict.fromkeys(boxes))
    selected = boxes[: settings.vlm_max_views]
    return (
        [
            view_for(
                image, box, "overview" if i == 0 else f"detail-{i}", settings.vlm_overview_side
            )
            for i, box in enumerate(selected)
        ],
        boxes[len(selected) :],
    )


def context_view(image, polygon, id):
    x0, y0, x1, y1 = bounds(polygon)
    height = max(12, y1 - y0)
    box = (
        max(0, math.floor(x0 - max(96, height * 4))),
        max(0, math.floor(y0 - height)),
        min(image.width, math.ceil(x1 + max(96, height * 4) + 1)),
        min(image.height, math.ceil(y1 + height + 1)),
    )
    return view_for(image, box, id)
