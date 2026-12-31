"""Estimate small camera roll using the alignment of printed text rows."""

import math

import cv2
import numpy as np
from PIL import Image


def correct(page: Image.Image) -> tuple[Image.Image, float]:
    """Return the rectified page and the applied counterclockwise angle."""
    reduced = page.copy()
    reduced.thumbnail((1100, 1100), Image.Resampling.LANCZOS)
    gray = np.asarray(reduced.convert("L"))
    height, width = gray.shape
    if min(height, width) < 45:
        return page, 0.0

    # Keep text and suppress large diagrams, lines, and background gradients.
    mask = cv2.adaptiveThreshold(gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
                                 cv2.THRESH_BINARY_INV, 31, 16)
    _, labels, stats, _ = cv2.connectedComponentsWithStats(mask)
    _, _, widths, heights, areas = stats.T
    keep = ((heights >= 4) & (heights <= min(55, height * .29)) &
            (widths >= 2) & (widths <= min(70, width * .10)) & (areas >= 8))
    keep[0] = False
    if keep.sum() < 12:
        return page, 0.0
    y, x = np.nonzero(keep[labels])
    x = x.astype(np.float32) - width / 2
    y = y.astype(np.float32) + width * .25

    def score(angle):
        rows = np.bincount(np.rint(y - math.tan(math.radians(angle)) * x).astype(np.intp))
        return float(rows @ rows)

    coarse = np.arange(-23.,24.,1.)
    estimate = coarse[int(np.argmax([score(angle) for angle in coarse]))]
    angles = np.unique(np.r_[coarse,estimate+np.arange(-1.,1.01,.25)])
    scores = np.array([score(angle) for angle in angles])
    best = int(np.argmax(scores))
    angle = float(angles[best])
    alternatives = scores[np.abs(angles - angle) >= 1.75]
    if (abs(angle) < .65 or abs(angle) > 22.5 or
            scores[best] < score(0.) * 1.025 or
            scores[best] < alternatives.max() * 1.015):
        return page, 0.0

    return page.rotate(angle, Image.Resampling.BICUBIC, expand=True, fillcolor="white"), angle
