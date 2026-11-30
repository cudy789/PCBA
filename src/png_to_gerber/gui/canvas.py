"""Zoomable/pannable image canvas with per-layer overlay items."""

from __future__ import annotations

import numpy as np
from PySide6.QtCore import QEvent, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import (
    QBrush,
    QColor,
    QImage,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QTransform,
)
from PySide6.QtWidgets import (
    QGraphicsEllipseItem,
    QGraphicsPathItem,
    QGraphicsPixmapItem,
    QGraphicsScene,
    QGraphicsView,
)

from ..paint import Tool, snap_line_end, snap_square_corner

# Preview tints per layer type (RGB).
TINTS = {
    "copper": (218, 140, 30),
    "mask": (46, 160, 90),
    "silkscreen": (120, 160, 255),
    "cut": (230, 60, 60),
}
OVERLAY_ALPHA = 160
CUT_PEN_WIDTH = 2.0

# One square per image pixel. Both colors stay in the dark theme, and they
# are far enough apart that a stray pixel breaks the alternation instead of
# blending into a large gray block.
_CHECK_DARK = QColor("#0e1016")
_CHECK_LIGHT = QColor("#4e5670")
_CHECK_FLAT = QColor("#2e3343")
_CANVAS_MARGIN = QColor("#1c1c1f")


def _checker_brush(opacity_percent: int = 100) -> QBrush:
    """Pixel checker shown behind transparent pixels.

    The tile is 2×2, so each square is one image pixel when the brush is
    drawn in scene coordinates. 0% is a flat dark slate; 100% is the full
    contrast between the two squares.
    """
    level = max(0, min(100, int(opacity_percent))) / 100.0
    image = QImage(2, 2, QImage.Format_RGB32)
    image.setDevicePixelRatio(1.0)
    image.fill(_CHECK_FLAT)
    painter = QPainter(image)
    painter.setOpacity(level)
    painter.fillRect(0, 0, 1, 1, _CHECK_LIGHT)
    painter.fillRect(1, 1, 1, 1, _CHECK_LIGHT)
    painter.fillRect(1, 0, 1, 1, _CHECK_DARK)
    painter.fillRect(0, 1, 1, 1, _CHECK_DARK)
    painter.end()
    return QBrush(QPixmap.fromImage(image))


def rgba_to_qimage(rgba: np.ndarray) -> QImage:
    h, w = rgba.shape[:2]
    data = np.ascontiguousarray(rgba)
    img = QImage(data.data, w, h, w * 4, QImage.Format_RGBA8888)
    return img.copy()  # detach from the numpy buffer


def mask_to_overlay_pixmap(mask: np.ndarray, tint: tuple[int, int, int]) -> QPixmap:
    h, w = mask.shape
    overlay = np.zeros((h, w, 4), dtype=np.uint8)
    on = mask > 0
    overlay[on, 0] = tint[0]
    overlay[on, 1] = tint[1]
    overlay[on, 2] = tint[2]
    overlay[on, 3] = OVERLAY_ALPHA
    return QPixmap.fromImage(rgba_to_qimage(overlay))


class ImageCanvas(QGraphicsView):
    """Displays the base image, tinted layer overlays, and the cut outline.

    In eyedropper mode a left click emits `pixel_picked(x, y)` instead of
    starting a pan drag. A paint tool takes the left button; middle-drag pans.
    """

    pixel_picked = Signal(int, int)
    stroke_started = Signal(int, int)
    stroke_moved = Signal(int, int)
    stroke_finished = Signal()
    line_committed = Signal(int, int, int, int)
    rectangle_committed = Signal(int, int, int, int)
    fill_at = Signal(int, int)
    # Candidate top-left, in canvas pixels, while a base image is being dragged.
    translate_preview = Signal(int, int)
    translate_finished = Signal(int, int)
    translate_cancelled = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._scene = QGraphicsScene(self)
        self.setScene(self._scene)
        self.setTransformationAnchor(QGraphicsView.AnchorUnderMouse)
        self.setDragMode(QGraphicsView.ScrollHandDrag)
        self.checker_opacity = 50
        self.checker_brush = _checker_brush(self.checker_opacity)
        # Flat theme color for anything the scene background does not cover.
        # The checker itself is drawn in scene space so it zooms with the art.
        self.setBackgroundBrush(QBrush(_CANVAS_MARGIN))
        self.viewport().setMouseTracking(True)

        self.base_item: QGraphicsPixmapItem | None = None
        self.base_items: dict[int, QGraphicsPixmapItem] = {}
        self._base_mirrored: dict[int, bool] = {}
        self._base_origin: dict[int, tuple[int, int]] = {}
        self._translate_target: int | None = None
        self._moving = False
        self._move_anchor = QPointF()
        self._move_start = (0, 0)
        self.overlay_items: dict[int, QGraphicsPixmapItem] = {}
        self.outline_items: dict[int, QGraphicsPathItem] = {}
        self.eyedropper_active = False
        self.tool = Tool.PAN
        self._image_size: tuple[int, int] | None = None  # (w, h)
        self._drawing = False
        self._panning = False
        self._pan_pos = QPointF()
        self._line_start: tuple[int, int] | None = None
        self._line_end: tuple[int, int] | None = None
        self._rect_anchor: tuple[int, int] | None = None
        self._rect_cursor: tuple[int, int] | None = None
        self._constrained = False
        self._preview: QGraphicsPathItem | None = None
        self._brush_cursor: QGraphicsEllipseItem | None = None
        self._brush_diameter = 1
        self._cursor_xy: tuple[int, int] | None = None
        self._setting_pan_margin = False
        # Back-layer editing. The overlay is drawn flipped, and pointer
        # coordinates are flipped back into image space so a stroke lands
        # where the cursor is.
        self.mirrored = False

    # ---- content management -------------------------------------------------

    def set_image(self, rgba: np.ndarray, fit: bool = True) -> None:
        """Show one base image. `fit=False` keeps the current zoom/pan."""
        self.set_bases([(0, rgba)], fit=fit)

    def set_bases(
        self,
        images: list[tuple[int, np.ndarray]],
        fit: bool = True,
        origins: dict[int, tuple[int, int]] | None = None,
    ) -> None:
        """Show every base image at its canvas offset.

        Later images paint above earlier ones. `origins` maps an image id to
        its top-left; missing ids sit at (0, 0). The artwork covers every
        placed image, and the view can scroll a full window past that.
        `fit=False` keeps the current zoom when the canvas size does not
        change. `base_item` is the first image, for callers that still track
        a single pixmap.
        """
        self._moving = False
        self._scene.clear()
        self.overlay_items.clear()
        self.outline_items.clear()
        self.base_items = {}
        self._base_mirrored = {}
        self._base_origin = {}
        self.base_item = None
        self._preview = None
        self._brush_cursor = None
        self._drawing = False
        self._line_start = None
        self._line_end = None
        self._rect_anchor = None
        self._rect_cursor = None
        origins = {} if origins is None else origins
        max_w = 0
        max_h = 0
        for image_id, rgba in images:
            origin = origins.get(image_id, (0, 0))
            ox, oy = int(origin[0]), int(origin[1])
            max_w = max(max_w, ox + int(rgba.shape[1]))
            max_h = max(max_h, oy + int(rgba.shape[0]))
        for z, (image_id, rgba) in enumerate(images):
            origin = origins.get(image_id, (0, 0))
            self._base_origin[image_id] = (int(origin[0]), int(origin[1]))
            item = self._scene.addPixmap(QPixmap.fromImage(rgba_to_qimage(rgba)))
            item.setZValue(z)
            self.base_items[image_id] = item
            self._place_base(item, image_id)
            if self.base_item is None:
                self.base_item = item
        same_size = self._image_size == (max_w, max_h) and max_w > 0
        self._image_size = (max_w, max_h) if images else None
        content = self._content_rect()
        if not images:
            self.resetTransform()
        elif fit or not same_size:
            self.fitInView(content, Qt.KeepAspectRatio)
        self._expand_pan_margin()
        self._place_brush_cursor()

    def set_checker_opacity(self, percent: int) -> None:
        """Set how strongly the transparency checkerboard is drawn (0-100)."""
        self.checker_opacity = max(0, min(100, int(percent)))
        self.checker_brush = _checker_brush(self.checker_opacity)
        self.viewport().update()

    def drawBackground(self, painter: QPainter, rect: QRectF) -> None:
        """Draw the checker in scene space, aligned to whole image pixels."""
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, False)
        painter.setBrushOrigin(QPointF(0, 0))
        painter.fillRect(rect, self.checker_brush)
        painter.restore()

    def set_base_pixels(self, image_id: int, rgba: np.ndarray) -> None:
        """Replace one base image's pixmap without rebuilding the scene."""
        item = self.base_items.get(image_id)
        if item is not None:
            item.setPixmap(QPixmap.fromImage(rgba_to_qimage(rgba)))
            self._place_base(item, image_id)

    def set_base_mirrored(self, image_id: int, mirrored: bool) -> None:
        """Draw one base image flipped left to right when it is on the back."""
        self._base_mirrored[image_id] = bool(mirrored)
        item = self.base_items.get(image_id)
        if item is not None:
            self._place_base(item, image_id)

    def set_base_origin(self, image_id: int, x: int, y: int) -> None:
        """Move one base image's pixmap. The scene size is left alone."""
        self._base_origin[image_id] = (max(0, int(x)), max(0, int(y)))
        item = self.base_items.get(image_id)
        if item is not None:
            self._place_base(item, image_id)

    def set_translate_target(self, image_id: int | None) -> None:
        """The base image a move-tool drag slides. `None` cancels a drag."""
        if image_id != self._translate_target:
            self.cancel_translate()
        self._translate_target = image_id

    def cancel_translate(self) -> None:
        """Drop a drag and ask the window to put the image back."""
        if not self._moving:
            return
        self._moving = False
        self.translate_cancelled.emit()

    def is_translating(self) -> bool:
        return self._moving

    def _place_base(self, item: QGraphicsPixmapItem, image_id: int) -> None:
        origin = self._base_origin.get(image_id, (0, 0))
        self._apply_item_mirror(item, self._base_mirrored.get(image_id, False), origin)

    def _apply_item_mirror(
        self,
        item: QGraphicsPixmapItem,
        mirrored: bool,
        origin: tuple[int, int] = (0, 0),
    ) -> None:
        """Flip a pixmap inside its own bounds, keeping its top-left at `origin`."""
        ox, oy = int(origin[0]), int(origin[1])
        if mirrored:
            transform = QTransform()
            transform.scale(-1, 1)
            item.setTransform(transform)
            item.setPos(ox + item.pixmap().width(), oy)
        else:
            item.setTransform(QTransform())
            item.setPos(ox, oy)

    def set_base_visible(self, visible: bool, image_id: int | None = None) -> None:
        """Hide or show one base image. With no id, the first image is used."""
        if image_id is None:
            item = self.base_item
        else:
            item = self.base_items.get(image_id)
        if item is not None:
            item.setVisible(visible)

    def set_mirrored(self, mirrored: bool) -> None:
        """Flip pointer input when the selected layer or base image is on the back."""
        self.mirrored = bool(mirrored)

    def set_layer_overlay(
        self,
        layer_id: int,
        mask: np.ndarray,
        layer_type_value: str,
        mirrored: bool = False,
    ) -> None:
        """Create or update the tinted overlay for one layer.

        A back layer is drawn flipped left to right, inside the same bounds.
        """
        tint = TINTS.get(layer_type_value, (255, 0, 255))
        pixmap = mask_to_overlay_pixmap(mask, tint)
        item = self.overlay_items.get(layer_id)
        if item is None:
            item = self._scene.addPixmap(pixmap)
            item.setZValue(10)
            self.overlay_items[layer_id] = item
        else:
            item.setPixmap(pixmap)
        self._apply_item_mirror(item, mirrored)

    def clear_layer_overlay(self, layer_id: int) -> None:
        """Remove a layer's filled tint, leaving any outline in place."""
        item = self.overlay_items.pop(layer_id, None)
        if item is not None:
            self._scene.removeItem(item)

    def set_layer_outline(self, layer_id: int, coords: list[tuple[float, float]]):
        """Create or update the smooth cut-outline path for a cut layer."""
        path = QPainterPath()
        if coords:
            path.moveTo(*coords[0])
            for pt in coords[1:]:
                path.lineTo(*pt)
            path.closeSubpath()
        item = self.outline_items.get(layer_id)
        if item is None:
            pen = QPen()
            pen.setColor("#FF2020")
            pen.setWidthF(CUT_PEN_WIDTH)
            pen.setCosmetic(True)
            item = self._scene.addPath(path, pen)
            item.setZValue(20)
            self.outline_items[layer_id] = item
        else:
            item.setPath(path)

    def set_layer_visible(self, layer_id: int, visible: bool) -> None:
        if layer_id in self.overlay_items:
            self.overlay_items[layer_id].setVisible(visible)
        if layer_id in self.outline_items:
            self.outline_items[layer_id].setVisible(visible)

    def remove_layer_items(self, layer_id: int) -> None:
        item = self.overlay_items.pop(layer_id, None)
        if item is not None:
            self._scene.removeItem(item)
        item = self.outline_items.pop(layer_id, None)
        if item is not None:
            self._scene.removeItem(item)

    def set_stroke_preview(self, points: list[tuple[float, float]], closed: bool = False) -> None:
        """Dashed overlay for a line or rectangle that has not been committed."""
        if self._preview is None:
            pen = QPen(QColor("#ffffff"))
            pen.setCosmetic(True)
            pen.setWidthF(1.5)
            pen.setStyle(Qt.DashLine)
            self._preview = self._scene.addPath(QPainterPath(), pen)
            self._preview.setZValue(30)
        path = QPainterPath()
        if points:
            path.moveTo(points[0][0] + 0.5, points[0][1] + 0.5)
            for x, y in points[1:]:
                path.lineTo(x + 0.5, y + 0.5)
            if closed and len(points) > 2:
                path.closeSubpath()
        self._preview.setPath(path)

    def clear_stroke_preview(self) -> None:
        if self._preview is not None:
            self._preview.setPath(QPainterPath())

    # ---- interaction ---------------------------------------------------------

    def set_tool(self, tool: Tool) -> None:
        self.cancel_translate()
        self.tool = tool
        self._drawing = False
        self._line_start = None
        self._line_end = None
        self.cancel_rectangle()
        self._apply_cursor()
        self._place_brush_cursor()

    def set_eyedropper(self, active: bool) -> None:
        self.eyedropper_active = active
        self._apply_cursor()
        self._place_brush_cursor()

    def set_brush_diameter(self, diameter: int) -> None:
        """Scene-space ring that shows where the next stamp will land."""
        self._brush_diameter = max(1, int(diameter))
        self._place_brush_cursor()

    def cancel_rectangle(self) -> None:
        self._rect_anchor = None
        self._rect_cursor = None
        self.clear_stroke_preview()

    def set_constrained(self, constrained: bool) -> None:
        """Snap the line or rectangle in progress while Ctrl is held."""
        self._constrained = bool(constrained)
        self._refresh_snap_preview()

    def _control_held(self, event) -> bool:
        return self._constrained or bool(event.modifiers() & Qt.KeyboardModifier.ControlModifier)

    def _snap_line(self, x: int, y: int, constrained: bool) -> tuple[int, int]:
        if not constrained or self._line_start is None:
            return x, y
        return snap_line_end(self._line_start[0], self._line_start[1], x, y)

    def _snap_rect(self, x: int, y: int, constrained: bool) -> tuple[int, int]:
        if not constrained or self._rect_anchor is None:
            return x, y
        return snap_square_corner(self._rect_anchor[0], self._rect_anchor[1], x, y)

    def _refresh_snap_preview(self) -> None:
        if self._line_start is not None and self._line_end is not None:
            end = self._snap_line(*self._line_end, self._constrained)
            self.set_stroke_preview([self._line_start, end])
        if self._rect_anchor is not None and self._rect_cursor is not None:
            corner = self._snap_rect(*self._rect_cursor, self._constrained)
            self._preview_rectangle(*corner)

    def _shows_brush_cursor(self) -> bool:
        return not self.eyedropper_active and self.tool in (
            Tool.BRUSH,
            Tool.LINE,
            Tool.RECTANGLE,
            Tool.ERASE,
        )

    def _place_brush_cursor(self) -> None:
        """Ellipse matching the stamp bounds, centered on the pixel under the cursor."""
        if not self._shows_brush_cursor() or self._cursor_xy is None or self._image_size is None:
            if self._brush_cursor is not None:
                self._brush_cursor.setVisible(False)
            return
        x, y = self._cursor_xy
        diameter = self._brush_diameter
        x0 = x - diameter // 2
        y0 = y - diameter // 2
        if self._brush_cursor is None:
            pen = QPen(QColor("#ffffff"))
            pen.setCosmetic(True)
            pen.setWidthF(1.25)
            self._brush_cursor = self._scene.addEllipse(x0, y0, diameter, diameter, pen)
            self._brush_cursor.setZValue(40)
            self._brush_cursor.setAcceptedMouseButtons(Qt.NoButton)
            self._brush_cursor.setBrush(QBrush(Qt.NoBrush))
            return
        self._brush_cursor.setRect(x0, y0, diameter, diameter)
        self._brush_cursor.setVisible(True)

    def _apply_cursor(self) -> None:
        if self.tool == Tool.MOVE and not self.eyedropper_active:
            self.setDragMode(QGraphicsView.NoDrag)
            self.viewport().setCursor(Qt.SizeAllCursor)
            return
        drawing = self.tool != Tool.PAN or self.eyedropper_active
        if drawing:
            self.setDragMode(QGraphicsView.NoDrag)
            self.viewport().setCursor(Qt.CrossCursor)
        else:
            self.setDragMode(QGraphicsView.ScrollHandDrag)
            self.viewport().unsetCursor()

    def _image_xy(self, event) -> tuple[int, int] | None:
        if self._image_size is None:
            return None
        pos = self.mapToScene(event.position().toPoint())
        x, y = int(pos.x()), int(pos.y())
        width, height = self._image_size
        if 0 <= x < width and 0 <= y < height:
            return x, y
        return None

    def _layer_xy(self, xy: tuple[int, int]) -> tuple[int, int]:
        """Image pixel for a point on screen. Back layers flip x."""
        if not self.mirrored or self._image_size is None:
            return xy
        width, _height = self._image_size
        x, y = xy
        return width - 1 - x, y

    def _preview_rectangle(self, x: int, y: int) -> None:
        if self._rect_anchor is None:
            return
        x0, y0 = self._rect_anchor
        self.set_stroke_preview([(x0, y0), (x, y0), (x, y), (x0, y)], closed=True)

    def mousePressEvent(self, event):
        if (
            self.eyedropper_active
            and event.button() == Qt.LeftButton
            and self._image_size is not None
        ):
            xy = self._image_xy(event)
            if xy is not None:
                self.pixel_picked.emit(*xy)
            event.accept()
            return
        if event.button() == Qt.LeftButton and self.tool == Tool.MOVE and not self.eyedropper_active:
            self._begin_translate(event)
            event.accept()
            return
        if event.button() == Qt.MiddleButton:
            self._panning = True
            self._pan_pos = event.position()
            self.viewport().setCursor(Qt.ClosedHandCursor)
            event.accept()
            return
        if event.button() == Qt.LeftButton and self.tool != Tool.PAN:
            xy = self._image_xy(event)
            if xy is None:
                event.accept()
                return
            x, y = xy
            if self.tool == Tool.FILL:
                self.fill_at.emit(*self._layer_xy(xy))
            elif self.tool == Tool.LINE:
                self._line_start = (x, y)
                self._line_end = (x, y)
                self.set_stroke_preview([(x, y), (x, y)])
            elif self.tool == Tool.RECTANGLE:
                if self._rect_anchor is None:
                    self._rect_anchor = (x, y)
                    self._rect_cursor = (x, y)
                    self._preview_rectangle(x, y)
                else:
                    corner = self._snap_rect(x, y, self._control_held(event))
                    x0, y0 = self._layer_xy(self._rect_anchor)
                    x, y = self._layer_xy(corner)
                    self._rect_anchor = None
                    self._rect_cursor = None
                    self.clear_stroke_preview()
                    self.rectangle_committed.emit(x0, y0, x, y)
            else:
                self._drawing = True
                self.stroke_started.emit(*self._layer_xy(xy))
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        xy = self._image_xy(event)
        self._cursor_xy = xy
        self._place_brush_cursor()
        if self._moving:
            self.translate_preview.emit(*self._translate_point(event))
            event.accept()
            return
        if self._panning:
            delta = event.position() - self._pan_pos
            self._pan_pos = event.position()
            self.horizontalScrollBar().setValue(int(self.horizontalScrollBar().value() - delta.x()))
            self.verticalScrollBar().setValue(int(self.verticalScrollBar().value() - delta.y()))
            event.accept()
            return
        if self._drawing and xy is not None:
            self.stroke_moved.emit(*self._layer_xy(xy))
            event.accept()
            return
        if self._line_start is not None and xy is not None:
            self._line_end = xy
            end = self._snap_line(*xy, self._control_held(event))
            self.set_stroke_preview([self._line_start, end])
            event.accept()
            return
        if self.tool == Tool.RECTANGLE and self._rect_anchor is not None and xy is not None:
            self._rect_cursor = xy
            self._preview_rectangle(*self._snap_rect(*xy, self._control_held(event)))
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if self._moving and event.button() == Qt.LeftButton:
            point = self._translate_point(event)
            self._moving = False
            self.translate_finished.emit(*point)
            event.accept()
            return
        if self._panning and event.button() == Qt.MiddleButton:
            self._panning = False
            self._apply_cursor()
            event.accept()
            return
        if self._line_start is not None and event.button() == Qt.LeftButton:
            raw = self._image_xy(event) or self._line_end or self._line_start
            end = self._layer_xy(self._snap_line(*raw, self._control_held(event)))
            start = self._layer_xy(self._line_start)
            self._line_start = None
            self._line_end = None
            self.clear_stroke_preview()
            self.line_committed.emit(start[0], start[1], end[0], end[1])
            event.accept()
            return
        if self._drawing and event.button() == Qt.LeftButton:
            xy = self._image_xy(event)
            self._drawing = False
            if xy is not None:
                self.stroke_moved.emit(*self._layer_xy(xy))
            self.stroke_finished.emit()
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def viewportEvent(self, event):
        if event.type() == QEvent.Type.Leave:
            self._cursor_xy = None
            self._place_brush_cursor()
        return super().viewportEvent(event)

    def _begin_translate(self, event) -> None:
        if self._translate_target is None or self._translate_target not in self.base_items:
            return
        self._moving = True
        self._move_anchor = self.mapToScene(event.position().toPoint())
        self._move_start = self._base_origin.get(self._translate_target, (0, 0))

    def _translate_point(self, event) -> tuple[int, int]:
        pos = self.mapToScene(event.position().toPoint())
        dx = int(round(pos.x() - self._move_anchor.x()))
        dy = int(round(pos.y() - self._move_anchor.y()))
        return self._move_start[0] + dx, self._move_start[1] + dy

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape and not event.isAutoRepeat() and self._moving:
            self.cancel_translate()
            event.accept()
            return
        if event.key() == Qt.Key_Control and not event.isAutoRepeat():
            self.set_constrained(True)
            event.accept()
            return
        super().keyPressEvent(event)

    def keyReleaseEvent(self, event):
        if event.key() == Qt.Key_Control and not event.isAutoRepeat():
            self.set_constrained(False)
            event.accept()
            return
        super().keyReleaseEvent(event)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._expand_pan_margin()

    def showEvent(self, event):
        super().showEvent(event)
        self._expand_pan_margin()

    def wheelEvent(self, event):
        factor = 1.25 if event.angleDelta().y() > 0 else 0.8
        point = event.position().toPoint()
        before = self.mapToScene(point)
        anchor = self.transformationAnchor()
        self.setTransformationAnchor(QGraphicsView.NoAnchor)
        self.scale(factor, factor)
        self.setTransformationAnchor(anchor)
        self._expand_pan_margin()
        self._restore_view_anchor(before, point)

    def _content_rect(self) -> QRectF:
        if not self._image_size:
            return QRectF(0, 0, 1, 1)
        width, height = self._image_size
        return QRectF(0, 0, max(width, 1), max(height, 1))

    def _expand_pan_margin(self) -> None:
        """Scroll one full view past the artwork on every side.

        The scene used to stop at the image, so a fitted or zoomed canvas
        could not move and its edges stayed glued to the window.
        """
        if self._setting_pan_margin:
            return
        self._setting_pan_margin = True
        try:
            content = self._content_rect()
            view = self.viewport().rect()
            if view.width() < 2 or view.height() < 2:
                padded = content
            else:
                top_left = self.mapToScene(view.topLeft())
                bottom_right = self.mapToScene(view.bottomRight())
                span_x = abs(bottom_right.x() - top_left.x())
                span_y = abs(bottom_right.y() - top_left.y())
                padded = content.adjusted(-span_x, -span_y, span_x, span_y)
            current = self._scene.sceneRect()
            if (
                abs(current.x() - padded.x()) <= 0.5
                and abs(current.y() - padded.y()) <= 0.5
                and abs(current.width() - padded.width()) <= 0.5
                and abs(current.height() - padded.height()) <= 0.5
            ):
                return
            anchor = self.mapToScene(view.topLeft())
            self._scene.setSceneRect(padded)
            if view.width() >= 2 and view.height() >= 2:
                self._restore_view_anchor(anchor, view.topLeft())
        finally:
            self._setting_pan_margin = False

    def _restore_view_anchor(self, scene_point: QPointF, view_point) -> None:
        """Put `scene_point` back at `view_point` after the scroll range changes."""
        placed = self.mapFromScene(scene_point)
        dx = int(round(placed.x() - view_point.x()))
        dy = int(round(placed.y() - view_point.y()))
        if dx:
            bar = self.horizontalScrollBar()
            bar.setValue(bar.value() + dx)
        if dy:
            bar = self.verticalScrollBar()
            bar.setValue(bar.value() + dy)
