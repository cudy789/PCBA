"""Sliding a base image on the shared canvas, and the layers that follow it."""

import re

import numpy as np
import pytest
from PIL import Image
from PySide6.QtCore import QEvent, QPointF, Qt
from PySide6.QtGui import QKeyEvent, QMouseEvent

from png_to_gerber.gui.main_window import MainWindow
from png_to_gerber.image_io import canvas_size, place_on_canvas
from png_to_gerber.model import LayerType, Project, Side
from png_to_gerber.paint import Tool
from png_to_gerber.project_io import ProjectFileError, load_project, project_from_dict, save_project
from png_to_gerber.translate import SNAP_DISTANCE, shift_runs, snap_offset

from conftest import COPPER_COLOR


def _save(path, rgba):
    Image.fromarray(rgba, "RGBA").save(path)


def _solid(h, w, rgb, alpha=255):
    image = np.zeros((h, w, 4), dtype=np.uint8)
    image[..., :3] = rgb
    image[..., 3] = alpha
    return image


@pytest.fixture
def window(qtbot):
    win = MainWindow()
    qtbot.addWidget(win)
    return win


def _color_layer(window, layer, color):
    window.layer_pane.select_layer(layer.id)
    window.inspector.apply_color(color)
    layer.close_radius = 0
    layer.min_island = 0
    layer.tolerance = 0
    window.flush_recompute()
    return layer


def _mouse(kind, pos, button=Qt.LeftButton, buttons=None):
    if buttons is None:
        buttons = Qt.NoButton if kind == QEvent.Type.MouseButtonRelease else button
    point = QPointF(pos)
    return QMouseEvent(kind, point, point, button, buttons, Qt.NoModifier)


def _prepare_view(view):
    view.resetTransform()
    view.setAlignment(Qt.AlignLeft | Qt.AlignTop)
    view.horizontalScrollBar().setValue(0)
    view.verticalScrollBar().setValue(0)


# ---- placement and snapping ---------------------------------------------------------------


def test_place_on_canvas_shifts_pixels_and_clips():
    block = np.full((2, 3), 7, dtype=np.uint8)
    placed = place_on_canvas(block, 5, 6, 2, 1)
    assert placed.shape == (5, 6)
    assert np.array_equal(placed[1:3, 2:5], block)
    assert placed[0].sum() == 0 and placed[:, :2].sum() == 0
    assert canvas_size([block, np.zeros((4, 1), np.uint8)], [(2, 1), (0, 0)]) == (4, 5)
    # No origins keeps the old top-left canvas.
    assert canvas_size([block, np.zeros((4, 1), np.uint8)]) == (4, 3)


def test_snap_lines_up_centers_and_sides():
    # A 40x20 image sitting at the origin. The moving image is 20x10.
    others = [(0, 0, 40, 20)]
    # Near the horizontal center (x = 10) and the bottom edge (y = 10).
    assert snap_offset(13, 8, 20, 10, others) == (10, 10)
    # Closer to the origin than to the center or the far edge.
    assert snap_offset(2, 2, 20, 10, others) == (0, 0)
    # The moving image's left edge meets the other's right edge.
    assert snap_offset(36, 0, 20, 10, others) == (40, 0)
    # Far from every guide, the position is kept.
    assert snap_offset(80, 50, 20, 10, others) == (80, 50)
    # A drag past the origin clamps instead of leaving an empty margin.
    assert snap_offset(-4, -2, 20, 10, others) == (0, 0)
    assert shift_runs([(1, 2, 3, 1), (4, 5, 1, -1)], 10, -3) == [
        (11, -1, 3, 1),
        (14, 2, 1, -1),
    ]


# ---- the tool ---------------------------------------------------------------------------------


def test_move_tool_is_only_available_for_a_selected_base_image(window, tmp_path):
    button = window.paint_toolbar.button(Tool.MOVE)
    assert button.isHidden()

    _save(tmp_path / "a.png", _solid(12, 12, (1, 1, 1)))
    _save(tmp_path / "b.png", _solid(12, 12, (2, 2, 2)))
    window.load_image(tmp_path / "a.png")
    window.layer_pane.select_base()
    assert not button.isHidden()
    assert button.isEnabled()

    window.set_paint_tool(Tool.MOVE)
    assert window.canvas.tool == Tool.MOVE
    assert window.paint_toolbar.button(Tool.MOVE).isChecked()
    assert not window.paint_toolbar.size_slider.isEnabled()

    window.add_image(tmp_path / "b.png")
    layer = window.add_layer(LayerType.COPPER)
    assert window.selected_layer() is layer
    assert button.isHidden()
    assert window.canvas.tool == Tool.PAN

    window.set_paint_tool(Tool.MOVE)
    assert window.canvas.tool == Tool.PAN

    window.layer_pane.select_base(window.project.images[0].id)
    assert not button.isHidden()
    window.set_paint_tool(Tool.MOVE)
    assert window.canvas.tool == Tool.MOVE


# ---- committing a move ------------------------------------------------------------------------


def _two_images(window, tmp_path):
    wide = _solid(20, 40, (240, 240, 240))
    wide[1:5, 1:5, :3] = (1, 2, 3)
    small = _solid(20, 20, (255, 255, 255))
    small[2:6, 2:6, :3] = COPPER_COLOR
    _save(tmp_path / "wide.png", wide)
    _save(tmp_path / "small.png", small)
    window.load_image(tmp_path / "wide.png")
    window.layer_pane.select_base(window.project.images[0].id)
    kept = _color_layer(window, window.add_layer(LayerType.COPPER), (1, 2, 3))
    window.add_image(tmp_path / "small.png")
    moved = _color_layer(window, window.add_layer(LayerType.COPPER), COPPER_COLOR)
    return kept, moved


def test_translating_a_base_image_moves_its_layers_and_leaves_the_other(window, tmp_path):
    kept, moved = _two_images(window, tmp_path)
    image = window.project.image_of(moved.id)
    window.layer_pane.select_layer(moved.id)
    window.set_brush_size(1)
    window.set_paint_tool(Tool.BRUSH)
    window.paint_stroke([(1, 8)])

    window.translate_base(image, 30, 0)

    assert (image.offset_x, image.offset_y) == (30, 0)
    assert window._canvas_shape() == (20, 50)
    mask = window.masks[moved.id]
    assert mask.shape == (20, 50)
    assert mask[2:6, 32:36].min() == 255  # the color block slid right by 30
    assert mask[2:6, 2:6].max() == 0
    assert mask[8, 31] == 255  # the hand-painted pixel slid with the block
    assert mask[8, 1] == 0
    # The other image's layer stays on the shared origin.
    assert window.project.images[0].offset_x == 0
    assert window.masks[kept.id][1:5, 1:5].min() == 255
    item = window.canvas.base_items[image.id]
    assert item.pos().x() == 30 and item.pos().y() == 0

    window.undo()
    image = window.project.image_of(moved.id)
    assert (image.offset_x, image.offset_y) == (0, 0)
    assert window.masks[moved.id][2:6, 2:6].min() == 255
    assert window.masks[moved.id][8, 1] == 255
    window.redo()
    assert window.project.image_of(moved.id).offset_x == 30
    assert window.masks[moved.id][8, 31] == 255


def test_a_negative_of_the_moved_layer_follows_it(window, tmp_path):
    _two_images(window, tmp_path)
    source = window.project.images[1].layers[0]
    window.layer_pane.select_base(window.project.images[0].id)
    negative = window.generate_negative([source.id], LayerType.MASK)
    window.flush_recompute()
    assert window.masks[negative.id][2, 2] == 0  # covered by the source block
    assert window.masks[negative.id][2, 0] == 255  # opaque on the source, not covered

    window.translate_base(window.project.images[1], 12, 0)
    mask = window.masks[negative.id]
    assert mask[2, 2] == 0  # the source image no longer covers this pixel
    assert mask[2, 14] == 0  # the block now covers the shifted pixel
    assert mask[2, 12] == 255


def test_painting_a_moved_base_image_uses_its_new_origin(window, tmp_path):
    _two_images(window, tmp_path)
    image = window.project.images[1]
    window.translate_base(image, 12, 4)
    window.layer_pane.select_base(image.id)
    window.set_brush_size(1)
    window.set_paint_color((9, 8, 7, 255))
    window.set_paint_tool(Tool.BRUSH)
    window.paint_stroke([(14, 6)])  # canvas pixel over the image's (2, 2)
    assert tuple(int(channel) for channel in window.image[2, 2]) == (9, 8, 7, 255)
    assert tuple(int(channel) for channel in window.image[6, 14, :3]) != (9, 8, 7)


def test_a_back_image_stays_mirrored_after_it_moves(window, tmp_path):
    _save(tmp_path / "a.png", _solid(10, 16, (3, 3, 3)))
    _save(tmp_path / "b.png", _solid(10, 8, (4, 4, 4)))
    window.load_image(tmp_path / "a.png")
    window.add_image(tmp_path / "b.png")
    image = window.project.images[1]
    window.layer_pane.select_base(image.id)
    window.base_panel.side_combo.setCurrentIndex(1)
    window.translate_base(image, 6, 3)
    item = window.canvas.base_items[image.id]
    assert image.side == Side.BACK
    assert item.transform().m11() == -1
    assert item.pos().x() == 6 + item.pixmap().width()
    assert item.pos().y() == 3


def test_dragging_snaps_to_the_other_images_center(window, tmp_path, qtbot):
    _two_images(window, tmp_path)
    image = window.project.images[1]
    window.layer_pane.select_base(image.id)
    window.set_paint_tool(Tool.MOVE)
    window.show()
    qtbot.waitExposed(window)
    view = window.canvas
    _prepare_view(view)

    def at(x, y):
        return view.mapFromScene(QPointF(float(x), float(y)))

    # 9px to the right of the origin. The other image is 40px wide, so the
    # 20px image's center sits at x = 10, inside the snap distance.
    view.mousePressEvent(_mouse(QEvent.Type.MouseButtonPress, at(2, 2)))
    view.mouseMoveEvent(_mouse(QEvent.Type.MouseMove, at(11, 2), buttons=Qt.LeftButton))
    assert view.is_translating()
    assert (image.offset_x, image.offset_y) == (0, 0)  # not committed yet
    assert view.base_items[image.id].pos().x() == 10

    view.mouseReleaseEvent(
        _mouse(QEvent.Type.MouseButtonRelease, at(11, 2), button=Qt.LeftButton)
    )
    assert not view.is_translating()
    assert (image.offset_x, image.offset_y) == (10, 0)
    assert window.masks[image.layers[0].id][2:6, 12:16].min() == 255


def test_escape_cancels_a_move_before_layers_update(window, tmp_path, qtbot):
    _two_images(window, tmp_path)
    image = window.project.images[1]
    layer = image.layers[0]
    window.layer_pane.select_base(image.id)
    window.set_paint_tool(Tool.MOVE)
    window.show()
    qtbot.waitExposed(window)
    view = window.canvas
    _prepare_view(view)

    def at(x, y):
        return view.mapFromScene(QPointF(float(x), float(y)))

    view.mousePressEvent(_mouse(QEvent.Type.MouseButtonPress, at(2, 2)))
    view.mouseMoveEvent(_mouse(QEvent.Type.MouseMove, at(11, 2), buttons=Qt.LeftButton))
    view.keyPressEvent(QKeyEvent(QEvent.Type.KeyPress, Qt.Key_Escape, Qt.NoModifier))
    assert not view.is_translating()
    assert (image.offset_x, image.offset_y) == (0, 0)
    assert view.base_items[image.id].pos().x() == 0
    assert window.masks[layer.id][2:6, 2:6].min() == 255
    # Releasing after cancel must not commit the slide the drag had previewed.
    view.mouseReleaseEvent(
        _mouse(QEvent.Type.MouseButtonRelease, at(11, 2), button=Qt.LeftButton)
    )
    assert (image.offset_x, image.offset_y) == (0, 0)


def test_offset_roundtrips_through_a_project_file(tmp_path):
    project = Project()
    first = project.add_image("left.png", str(tmp_path / "left.png"))
    second = project.add_image("right.png", str(tmp_path / "right.png"))
    second.offset_x = 15
    second.offset_y = 4
    loaded = load_project(save_project(tmp_path / "moved.prj", project))
    assert (loaded.images[0].offset_x, loaded.images[0].offset_y) == (0, 0)
    assert (loaded.images[1].offset_x, loaded.images[1].offset_y) == (15, 4)
    assert first.name == "left.png"

    data = {
        "format": "png_to_gerber_project",
        "version": 1,
        "layers": [],
        "background": {"removed": True, "tolerance": 0},
        "offset": [-1, 0],
    }
    with pytest.raises(ProjectFileError, match="offset"):
        project_from_dict(data)


def _coord_bounds_mm(path):
    coords = [
        (int(x), int(y))
        for x, y in re.findall(r"X(-?\d+)Y(-?\d+)D0[12]\*", path.read_text())
    ]
    xs = [c[0] / 1_000_000 for c in coords]
    ys = [c[1] / 1_000_000 for c in coords]
    return min(xs), min(ys), max(xs), max(ys)


def test_translated_outline_exports_at_the_specified_board_size(window, tmp_path):
    """Edge.Cuts spans the requested millimeters after a card is placed on a larger image.

    The page is 120 by 100 px and the card is 80 by 40, sitting at (10, 8), the
    same situation as a cropped card aligned inside a full-frame back image.
    Mapping the whole canvas onto 50 by 67.89 mm would make the card about
    33.33 by 27.16 mm. The manufactured outline is the card, so the file is
    50 by 67.89 mm, and sliding the card again does not resize or shift it.
    """
    cut_color = (1, 51, 29)
    back_color = (0, 170, 170)
    page = _solid(100, 120, (0, 0, 0))
    card = _solid(40, 80, cut_color)
    card[6:16, 8:18, :3] = COPPER_COLOR
    card[10:20, 4:12, :3] = back_color
    _save(tmp_path / "page.png", page)
    _save(tmp_path / "card.png", card)

    window.load_image(tmp_path / "page.png")
    window.add_image(tmp_path / "card.png")
    card_image = window.project.images[1]
    window.layer_pane.select_base(card_image.id)
    cut = _color_layer(window, window.add_layer(LayerType.CUT), cut_color)
    cut.smoothness = 0
    _color_layer(window, window.add_layer(LayerType.COPPER), COPPER_COLOR)
    back = window.add_layer(LayerType.COPPER)
    back.side = Side.BACK
    _color_layer(window, back, back_color)
    window.flush_recompute()
    window.translate_base(card_image, 10, 8)

    written = {path.suffix: path for path in window.export_gerbers(tmp_path, "board", 50.0, 67.89)}
    edge = _coord_bounds_mm(written[".gm1"])
    assert edge[0] == pytest.approx(0.0, abs=1e-4)
    assert edge[1] == pytest.approx(0.0, abs=1e-4)
    assert edge[2] == pytest.approx(50.0, abs=1e-4)
    assert edge[3] == pytest.approx(67.89, abs=1e-4)

    # Copper stays at the same spot on the card. The back feature, on the
    # card's left, is mirrored across the card rather than the larger page.
    front = _coord_bounds_mm(written[".gtl"])
    assert front[2] == pytest.approx(11.25, abs=1e-3)
    back_bounds = _coord_bounds_mm(written[".gbl"])
    assert back_bounds[0] == pytest.approx(42.5, abs=1e-3)
    assert back_bounds[2] == pytest.approx(47.5, abs=1e-3)

    window.translate_base(card_image, 22, 15)
    moved = {path.suffix: path for path in window.export_gerbers(tmp_path, "moved", 50.0, 67.89)}
    assert _coord_bounds_mm(moved[".gm1"]) == pytest.approx(edge, abs=1e-4)
    assert _coord_bounds_mm(moved[".gtl"]) == pytest.approx(front, abs=1e-4)
    assert _coord_bounds_mm(moved[".gbl"]) == pytest.approx(back_bounds, abs=1e-4)


def test_translating_a_full_bleed_cut_keeps_the_board_size(window, tmp_path):
    """Sliding one image grows the canvas and must not shrink the board."""
    cut_color = (240, 240, 235)
    card = _solid(20, 40, cut_color)
    path = tmp_path / "card.png"
    _save(path, card)
    window.load_image(path)
    cut = _color_layer(window, window.add_layer(LayerType.CUT), cut_color)
    cut.smoothness = 0
    window.flush_recompute()

    before = window.export_gerbers(tmp_path, "before", 40.0, 20.0)
    edge = _coord_bounds_mm(next(path for path in before if path.suffix == ".gm1"))
    assert edge[0] == pytest.approx(0.0, abs=1e-4)
    assert edge[2] == pytest.approx(40.0, abs=1e-4)
    assert edge[3] == pytest.approx(20.0, abs=1e-4)

    window.translate_base(window.project.images[0], 12, 6)
    assert window._canvas_shape() == (26, 52)
    after = window.export_gerbers(tmp_path, "after", 40.0, 20.0)
    assert _coord_bounds_mm(next(path for path in after if path.suffix == ".gm1")) == pytest.approx(
        (0.0, 0.0, 40.0, 20.0), abs=1e-4
    )


def test_locked_aspect_follows_the_outline_not_the_canvas(window, tmp_path):
    """A locked height follows the cut, so the Gerber is not stretched to the canvas.

    The page is square and the card is 80 by 40. Locking to the page would
    make a 50 mm board 50 mm tall and stretch the card. The manufactured
    outline is the card, so the locked height is 25 mm and a square patch
    stays square.
    """
    cut_color = (1, 51, 29)
    page = _solid(100, 100, (0, 0, 0))
    card = _solid(40, 80, cut_color)
    card[10:20, 10:20, :3] = COPPER_COLOR
    _save(tmp_path / "page.png", page)
    _save(tmp_path / "card.png", card)
    window.load_image(tmp_path / "page.png")
    window.add_image(tmp_path / "card.png")
    card_image = window.project.images[1]
    window.layer_pane.select_base(card_image.id)
    window.project.board.width_mm = 50.0
    window.project.board.height_mm = 50.0
    window.project.board.lock_aspect = True
    cut = window.add_layer(LayerType.CUT)
    cut.smoothness = 0
    _color_layer(window, cut, cut_color)
    _color_layer(window, window.add_layer(LayerType.COPPER), COPPER_COLOR)
    window.flush_recompute()

    assert window.project.board.height_mm == 25.0
    dialog = window._board_dialog(export_mode=True)
    assert dialog.height_spin.value() == pytest.approx(25.0)
    assert dialog.width_spin.value() == pytest.approx(50.0)

    written = {
        path.suffix: path
        for path in window.export_gerbers(tmp_path, "board", 50.0, window.project.board.height_mm)
    }
    edge = _coord_bounds_mm(written[".gm1"])
    assert edge[2] - edge[0] == pytest.approx(50.0, abs=1e-4)
    assert edge[3] - edge[1] == pytest.approx(25.0, abs=1e-4)
    copper = _coord_bounds_mm(written[".gtl"])
    assert copper[2] - copper[0] == pytest.approx(copper[3] - copper[1], abs=1e-3)
