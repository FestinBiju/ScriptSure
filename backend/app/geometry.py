"""Explicit source/view transforms. Generated text never determines geometry."""

from dataclasses import dataclass

import cv2
import numpy as np
from PIL import Image


def validated_polygon(polygon, size=None, *, quadrilateral=True):
    points = np.asarray(polygon, dtype=np.float64)
    if (
        points.ndim != 2
        or points.shape[1] != 2
        or len(points) < 3
        or (quadrilateral and len(points) != 4)
        or not np.isfinite(points).all()
    ):
        raise ValueError("Invalid polygon vertices")
    contour = points.astype(np.float32)
    if (quadrilateral and not cv2.isContourConvex(contour)) or abs(cv2.contourArea(contour)) < 1:
        raise ValueError("Polygon must be convex and nondegenerate")
    if size is not None:
        w, h = size
        if (
            w < 1
            or h < 1
            or (
                points[:, 0].max() < 0
                or points[:, 1].max() < 0
                or points[:, 0].min() >= w
                or points[:, 1].min() >= h
            )
        ):
            raise ValueError("Polygon is outside the source image")
    return points


@dataclass(frozen=True)
class Transform:
    """A homography from source coordinates to a derived view."""

    matrix: tuple[tuple[float, float, float], ...]

    def __post_init__(self):
        value = np.asarray(self.matrix, dtype=float)
        if value.shape != (3, 3) or not np.isfinite(value).all():
            raise ValueError("Invalid transform")
        if abs(np.linalg.det(value)) < 1e-12:
            raise ValueError("Noninvertible transform")

    @classmethod
    def identity(cls):
        return cls(((1, 0, 0), (0, 1, 0), (0, 0, 1)))

    @classmethod
    def translation(cls, x, y):
        return cls(((1, 0, x), (0, 1, y), (0, 0, 1)))

    def map(self, points):
        value = np.asarray(points, dtype=float)
        if value.ndim != 2 or value.shape[1] != 2 or not np.isfinite(value).all():
            raise ValueError("Invalid points")
        homogeneous = np.column_stack((value, np.ones(len(value)))) @ np.asarray(self.matrix).T
        if np.any(np.abs(homogeneous[:, 2]) < 1e-10):
            raise ValueError("Point maps to infinity")
        return (homogeneous[:, :2] / homogeneous[:, 2:]).tolist()

    def inverse(self):
        return Transform(tuple(map(tuple, np.linalg.inv(self.matrix))))

    def then(self, following):
        return Transform(tuple(map(tuple, np.asarray(following.matrix) @ self.matrix)))


def rectify(image: Image.Image, polygon, padding=0):
    points = validated_polygon(polygon, image.size).astype(np.float32)
    width = max(np.linalg.norm(points[1] - points[0]), np.linalg.norm(points[2] - points[3]))
    height = max(np.linalg.norm(points[3] - points[0]), np.linalg.norm(points[2] - points[1]))
    w, h = max(2, int(np.ceil(width))), max(2, int(np.ceil(height)))
    p = max(0, int(padding))
    target = np.float32([[p, p], [w - 1 + p, p], [w - 1 + p, h - 1 + p], [p, h - 1 + p]])
    matrix = cv2.getPerspectiveTransform(points, target)
    pixels = cv2.warpPerspective(
        np.asarray(image.convert("RGB")),
        matrix,
        (w + 2 * p, h + 2 * p),
        borderMode=cv2.BORDER_CONSTANT,
        borderValue=(255, 255, 255),
    )
    return Image.fromarray(pixels), Transform(tuple(map(tuple, matrix)))


def polygon_iou(first, second):
    a, b = validated_polygon(first).astype(np.float32), validated_polygon(second).astype(np.float32)
    intersection, _ = cv2.intersectConvexConvex(a, b)
    union = abs(cv2.contourArea(a)) + abs(cv2.contourArea(b)) - intersection
    return float(max(0, intersection) / union) if union > 0 else 0.0
