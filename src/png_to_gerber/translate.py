"""Slide a base image across the shared canvas and snap it to the others.

Offsets are canvas pixels, origin at the top-left, and never negative: the
board grows to the right and down. Snapping lines up centers and sides with
the other images, and also lets one image's edge meet the opposite edge of
another. A move is committed as a whole; callers shift that image's layers
after the offset is final.
"""

from __future__ import annotations

SNAP_DISTANCE = 8


def shift_runs(runs, dx: int, dy: int) -> list[tuple[int, int, int, int]]:
    """Move horizontal paint runs `(x, y, width, value)` by a canvas delta."""
    dx, dy = int(dx), int(dy)
    return [
        (int(x) + dx, int(y) + dy, int(width), int(value))
        for x, y, width, value in runs
    ]


def snap_offset(
    x: int,
    y: int,
    width: int,
    height: int,
    others,
    threshold: int = SNAP_DISTANCE,
) -> tuple[int, int]:
    """Snap a rect's top-left so it lines up with `others`.

    Each other rect is `(x, y, width, height)`. Horizontal and vertical snap
    independently. Within `threshold` pixels the closest guide wins; a tie
    keeps the smaller coordinate. Guides are:

    - the same side (left to left, right to right, and the same for top/bottom)
    - the center of each image
    - an edge meeting the opposite edge, so two images can sit flush
    - the canvas origin

    The result is clamped to ``x >= 0`` and ``y >= 0``.
    """
    width = int(width)
    height = int(height)
    guides_x = [0]
    guides_y = [0]
    for ox, oy, other_w, other_h in others:
        ox, oy, other_w, other_h = int(ox), int(oy), int(other_w), int(other_h)
        guides_x.extend(
            (
                ox,  # left to left
                ox + other_w - width,  # right to right
                ox + other_w,  # left against their right
                ox - width,  # right against their left
                ox + (other_w - width) // 2,  # centers
            )
        )
        guides_y.extend(
            (
                oy,
                oy + other_h - height,
                oy + other_h,
                oy - height,
                oy + (other_h - height) // 2,
            )
        )
    return (
        _snap_axis(int(x), guides_x, threshold),
        _snap_axis(int(y), guides_y, threshold),
    )


def _snap_axis(value: int, guides, threshold: int) -> int:
    best = value
    best_dist = threshold + 1
    for guide in guides:
        guide = int(guide)
        if guide < 0:
            continue
        dist = abs(guide - value)
        if dist > threshold:
            continue
        if dist < best_dist or (dist == best_dist and guide < best):
            best = guide
            best_dist = dist
    return max(0, best)
