"""Exporting layer PNGs and an optional rendered picture of the board."""

import numpy as np
import pytest
from PIL import Image
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QMessageBox
from shapely.geometry import box

from gerber_reader import mismatch, rasterize, read_regions

from png_to_gerber.geometry import combine_cut_outlines
from png_to_gerber.gerber import ExportError
from png_to_gerber.gui.image_export_dialog import ImageExportDialog
from png_to_gerber.gui.main_window import MainWindow
from png_to_gerber.image_export import (
    BARE_RGB,
    COPPER_RGB,
    COVERED_COPPER_RGB,
    LAYER_TINTS,
    RENDER_BACK_NAME,
    RENDER_FRONT_NAME,
    RENDER_NAME,
    SILK_RGB,
    SOLDERMASK_RGB,
    cut_perimeter_rgba,
    layer_png_name,
    layer_rgba,
    render_jobs,
    render_pcb,
    safe_filename,
    view_from_back,
)
from png_to_gerber.model import Layer, LayerType, Side

from conftest import BOARD_COLOR, COPPER_COLOR, SILK_COLOR


def _layer(layer_type, name="Layer"):
    return Layer(name=name, layer_type=layer_type, has_color=True)


def _open(path):
    return np.array(Image.open(path))


def test_layer_rgba_is_solid_only_where_the_mask_is_on():
    mask = np.zeros((4, 5), dtype=np.uint8)
    mask[1, 2] = 255
    image = layer_rgba(mask, LayerType.COPPER)
    assert image.shape == (4, 5, 4)
    assert tuple(image[1, 2]) == (*LAYER_TINTS[LayerType.COPPER], 255)
    assert int(image[:, :, 3].sum()) == 255


def test_cut_perimeter_is_only_the_outline():
    image = cut_perimeter_rgba(8, 8, box(2, 2, 6, 6))
    assert image.shape == (8, 8, 4)
    assert image[3, 3, 3] == 0  # interior
    assert image[0, 0, 3] == 0  # outside
    assert np.all(image[2:6, 5, 3] == 255)  # right side of the shape
    assert np.all(image[5, 2:6, 3] == 255)  # bottom side of the shape
    assert np.all(image[2:6, 6, 3] == 0)  # not the pixel past the right edge
    assert np.all(image[6, 2:6, 3] == 0)
    opaque = image[:, :, 3] > 0
    assert np.all(image[opaque][:, :3] == LAYER_TINTS[LayerType.CUT])
    assert int(opaque.sum()) == 12


def test_cut_perimeter_keeps_the_bottom_and_right_image_edges():
    image = cut_perimeter_rgba(8, 8, box(0, 0, 8, 8))
    assert image[4, 7, 3] == 255
    assert image[7, 4, 3] == 255
    assert image[7, 7, 3] == 255
    assert image[3, 3, 3] == 0


def test_render_shows_copper_through_openings_and_silk_on_top():
    size = 8
    copper = np.zeros((size, size), dtype=np.uint8)
    copper[2:6, 2:6] = 255
    copper[3, 3] = 0  # hole
    opening = np.zeros((size, size), dtype=np.uint8)
    opening[2, 2] = 255  # copper visible here
    opening[3, 3] = 255  # opening over the hole stays mask-colored
    opening[4, 4] = 255  # covered by silkscreen
    silk = np.zeros((size, size), dtype=np.uint8)
    silk[4, 4] = 255
    silk[0, 0] = 255  # outside the board, so it must not appear
    parts = [
        (_layer(LayerType.COPPER), copper),
        (_layer(LayerType.MASK), opening),
        (_layer(LayerType.SILKSCREEN), silk),
    ]
    image = render_pcb(size, size, parts, cut_polygon=box(2, 2, 6, 6))

    assert image[0, 0, 3] == 0
    assert image[1, 1, 3] == 0
    assert tuple(image[2, 2]) == (*COPPER_RGB, 255)
    assert tuple(image[3, 3]) == (*BARE_RGB, 255)  # opening with no copper
    assert tuple(image[4, 4]) == (*SILK_RGB, 255)
    assert tuple(image[5, 5]) == (*COVERED_COPPER_RGB, 255)  # copper under the mask stays visible


def test_render_unions_every_copper_layer_and_keeps_bare_openings():
    """Copper away from the openings stays exposed, and openings add together."""
    size = 12
    copper_a = np.zeros((size, size), dtype=np.uint8)
    copper_a[1:5, 1:5] = 255
    copper_b = np.zeros((size, size), dtype=np.uint8)
    copper_b[1:5, 8:11] = 255  # separate copper layer, no opening over it
    opening_a = np.zeros((size, size), dtype=np.uint8)
    opening_a[2:4, 2:4] = 255  # overlaps part of copper A
    opening_a[7:10, 1:4] = 255  # bare opening
    opening_b = np.zeros((size, size), dtype=np.uint8)
    opening_b[7:10, 5:8] = 255  # second mask layer, also bare
    silk = np.zeros((size, size), dtype=np.uint8)
    silk[2, 2] = 255  # on top of exposed copper
    parts = [
        (_layer(LayerType.COPPER, "Copper A"), copper_a),
        (_layer(LayerType.COPPER, "Copper B"), copper_b),
        (_layer(LayerType.MASK, "Opening A"), opening_a),
        (_layer(LayerType.MASK, "Opening B"), opening_b),
        (_layer(LayerType.SILKSCREEN, "Legend"), silk),
    ]
    image = render_pcb(size, size, parts)

    assert tuple(image[1, 1, :3]) == COVERED_COPPER_RGB  # copper A outside any opening
    assert tuple(image[3, 3, :3]) == COPPER_RGB  # copper A inside an opening
    assert tuple(image[2, 9, :3]) == COVERED_COPPER_RGB  # copper B, no opening at all
    assert tuple(image[8, 2, :3]) == BARE_RGB
    assert tuple(image[8, 6, :3]) == BARE_RGB  # the other mask layer
    assert tuple(image[2, 2, :3]) == SILK_RGB
    assert tuple(image[0, 0, :3]) == SOLDERMASK_RGB
    assert image[0, 0, 3] == 255


def test_copper_with_no_opening_is_a_lighter_green():
    """Covered copper reads as solder mask over a trace, not bare copper."""
    red, green, blue = COVERED_COPPER_RGB
    assert green > red + 30
    assert green > blue
    assert green > SOLDERMASK_RGB[1]
    assert sum(COVERED_COPPER_RGB) > sum(SOLDERMASK_RGB)

    copper = np.zeros((4, 4), dtype=np.uint8)
    copper[1:3, 1:3] = 255
    image = render_pcb(4, 4, [(_layer(LayerType.COPPER), copper)])
    assert tuple(image[1, 1, :3]) == COVERED_COPPER_RGB
    assert tuple(image[0, 0, :3]) == SOLDERMASK_RGB
    assert image[0, 0, 3] == 255


def test_render_falls_back_to_the_cut_mask_when_there_is_no_outline():
    cut = np.zeros((4, 4), dtype=np.uint8)
    cut[1:3, 1:3] = 255
    image = render_pcb(4, 4, [(_layer(LayerType.CUT), cut)])
    assert image[0, 0, 3] == 0
    assert tuple(image[1, 1]) == (*SOLDERMASK_RGB, 255)


def test_both_sides_render_as_separate_pictures():
    front_copper = np.zeros((6, 8), dtype=np.uint8)
    front_copper[1:3, 1:3] = 255
    back_copper = np.zeros((6, 8), dtype=np.uint8)
    back_copper[1:3, 5:7] = 255
    opening = np.zeros((6, 8), dtype=np.uint8)
    opening[1, 1] = 255
    cut = np.zeros((6, 8), dtype=np.uint8)
    cut[1:5, 1:7] = 255
    parts = [
        (_layer(LayerType.COPPER, "Front copper"), front_copper),
        (
            Layer(
                name="Back copper",
                layer_type=LayerType.COPPER,
                side=Side.BACK,
                has_color=True,
            ),
            back_copper,
        ),
        (_layer(LayerType.MASK, "Front opening"), opening),
        (_layer(LayerType.CUT, "Outline"), cut),
    ]
    jobs = render_jobs("card", parts)
    assert [stem for stem, _job_parts, _from_back in jobs] == [
        f"card-{RENDER_FRONT_NAME}",
        f"card-{RENDER_BACK_NAME}",
    ]
    pictures = {}
    for stem, job_parts, from_back in jobs:
        shown, outline = view_from_back(job_parts, None, 8) if from_back else (job_parts, None)
        pictures[stem] = render_pcb(6, 8, shown, outline)
    front = pictures[f"card-{RENDER_FRONT_NAME}"]
    back = pictures[f"card-{RENDER_BACK_NAME}"]
    assert tuple(front[1, 1, :3]) == COPPER_RGB
    assert tuple(front[2, 2, :3]) == COVERED_COPPER_RGB
    assert tuple(front[1, 5, :3]) == SOLDERMASK_RGB  # back copper stays off the front
    assert tuple(back[1, 6, :3]) == COVERED_COPPER_RGB  # back copper stays where it was drawn
    assert tuple(back[1, 1, :3]) == SOLDERMASK_RGB
    assert front[0, 0, 3] == 0 and back[0, 0, 3] == 0  # the cut clips both

    only_back = render_jobs("card", parts[1:2])
    assert [(stem, from_back) for stem, _job_parts, from_back in only_back] == [
        (f"card-{RENDER_NAME}", True)
    ]


def test_back_view_mirrors_the_cut_and_leaves_artwork_in_place():
    """Looking from behind flips the board edge and not the copper on it."""
    copper = np.zeros((6, 10), dtype=np.uint8)
    copper[2:4, 4:5] = 255
    cut = np.zeros((6, 10), dtype=np.uint8)
    cut[:, :7] = 255
    back = Layer(name="Back copper", layer_type=LayerType.COPPER, side=Side.BACK, has_color=True)
    parts = [(back, copper), (_layer(LayerType.CUT, "Outline"), cut)]
    shown, outline = view_from_back(parts, box(0, 0, 7, 6), 10)
    image = render_pcb(6, 10, shown, outline)
    assert tuple(image[2, 4, :3]) == COVERED_COPPER_RGB
    assert tuple(image[2, 5, :3]) == SOLDERMASK_RGB  # not the mirrored column
    assert image[2, 0, 3] == 0  # the left edge of the cut moved to the right
    assert tuple(image[2, 9, :3]) == SOLDERMASK_RGB
    assert image[2, 9, 3] == 255


def test_layer_filenames_are_safe_and_do_not_collide():
    assert safe_filename("  ") == "layer"
    used = set()
    assert layer_png_name("card", "Copper 1", used) == "card-Copper_1.png"
    assert layer_png_name("card", "PCB", {f"card-{RENDER_NAME}".lower()}) == "card-PCB_2.png"
    both_sides = {
        f"card-{RENDER_FRONT_NAME}".lower(),
        f"card-{RENDER_BACK_NAME}".lower(),
    }
    assert layer_png_name("card", "PCB-Front", set(both_sides)) == "card-PCB-Front_2.png"


def test_dialog_lists_layers_and_requires_a_choice(qtbot, tmp_path):
    front = Layer(name="Pads", layer_type=LayerType.COPPER, side=Side.FRONT, has_color=True)
    back = Layer(
        name="Ground",
        layer_type=LayerType.COPPER,
        side=Side.BACK,
        visible=False,
        has_color=True,
    )
    bare = Layer(name="Empty", layer_type=LayerType.MASK, has_color=False)
    dialog = ImageExportDialog(
        [(front, True), (back, True), (bare, False)], "card", "", parent=None
    )
    qtbot.addWidget(dialog)
    assert [dialog.list.item(row).text() for row in range(3)] == [
        "Pads — Copper, front",
        "Ground — Copper, back",
        "Empty — Solder mask opening, front",
    ]
    assert dialog.selected_ids() == [front.id]
    assert dialog.list.item(1).flags() & Qt.ItemIsEnabled
    assert not (dialog.list.item(2).flags() & Qt.ItemIsEnabled)
    assert not dialog.wants_render()

    assert dialog.validate() == "Choose an output folder."
    dialog.dir_edit.setText(str(tmp_path / "missing-file"))
    (tmp_path / "missing-file").write_text("x")
    dialog.dir_edit.setText(str(tmp_path / "missing-file"))
    assert "not a folder" in dialog.validate()

    dialog.dir_edit.setText(str(tmp_path))
    dialog.name_edit.setText("a/b")
    assert "not allowed" in dialog.validate()
    dialog.name_edit.setText("card")
    dialog.list.item(0).setCheckState(Qt.Unchecked)
    assert "at least one" in dialog.validate()

    dialog.render_check.setChecked(True)
    assert dialog.validate() is None
    assert dialog.wants_render()
    dialog._on_accept()
    assert dialog.result() == QDialog.Accepted
    out_dir, name, ids, render = dialog.values()
    assert (out_dir, name, ids, render) == (tmp_path, "card", [], True)


def test_dialog_refuses_a_render_when_no_layer_has_a_mask(qtbot, tmp_path):
    bare = Layer(name="Empty", layer_type=LayerType.COPPER, has_color=False)
    dialog = ImageExportDialog([(bare, False)], "card", str(tmp_path))
    qtbot.addWidget(dialog)
    dialog.render_check.setChecked(True)
    assert "color" in dialog.validate()


def test_export_image_without_an_image_explains(qtbot, monkeypatch):
    win = MainWindow()
    qtbot.addWidget(win)
    messages = []
    monkeypatch.setattr(
        QMessageBox, "information", lambda *args, **kwargs: messages.append(args[2])
    )
    win.export_image_action.trigger()
    assert messages == ["Open an image first."]


def test_export_image_action_opens_the_dialog(qtbot, fixture_image_path, monkeypatch):
    win = MainWindow()
    qtbot.addWidget(win)
    win.load_image(fixture_image_path)
    copper = win.add_layer(LayerType.COPPER)
    win.inspector.apply_color(COPPER_COLOR)
    win.add_layer(LayerType.MASK)
    captured = {}

    def reject(dialog):
        captured["dialog"] = dialog
        return ImageExportDialog.Rejected

    monkeypatch.setattr(ImageExportDialog, "exec", reject)
    win.export_image_action.trigger()
    dialog = captured["dialog"]
    assert dialog.windowTitle() == "Export image"
    assert dialog.dir_edit.text() == str(fixture_image_path.parent)
    assert dialog.name_edit.text() == fixture_image_path.stem
    assert dialog.selected_ids() == [copper.id]
    assert not (dialog.list.item(1).flags() & Qt.ItemIsEnabled)


def test_accepting_the_dialog_writes_checked_layers_and_the_render(
    qtbot, fixture_image_path, tmp_path, monkeypatch
):
    win = MainWindow()
    qtbot.addWidget(win)
    win.load_image(fixture_image_path)
    win.add_layer(LayerType.COPPER)
    win.inspector.apply_color(COPPER_COLOR)
    win.add_layer(LayerType.SILKSCREEN)
    win.inspector.apply_color(SILK_COLOR)

    def accept(dialog):
        dialog.list.item(1).setCheckState(Qt.Unchecked)
        dialog.render_check.setChecked(True)
        dialog.dir_edit.setText(str(tmp_path))
        dialog.name_edit.setText("art")
        return ImageExportDialog.Accepted

    messages = []
    monkeypatch.setattr(ImageExportDialog, "exec", accept)
    monkeypatch.setattr(
        QMessageBox, "information", lambda *args, **kwargs: messages.append(args[2])
    )
    win.export_image_action.trigger()

    copper_path = tmp_path / "art-Copper_1.png"
    assert copper_path.is_file()
    assert not (tmp_path / "art-Silkscreen_1.png").exists()
    rendered_path = tmp_path / "art-PCB.png"
    assert rendered_path.is_file()
    assert "art-Copper_1.png" in messages[0]
    assert "art-PCB.png" in messages[0]
    assert "Silkscreen" not in messages[0]

    layer = _open(copper_path)
    assert tuple(layer[40, 40]) == (*LAYER_TINTS[LayerType.COPPER], 255)
    assert layer[20, 20, 3] == 0
    assert layer[90, 120, 3] == 0

    rendered = _open(rendered_path)
    assert tuple(rendered[40, 40, :3]) == COVERED_COPPER_RGB
    assert tuple(rendered[60, 60, :3]) == SOLDERMASK_RGB  # hole in the copper
    assert tuple(rendered[90, 120, :3]) == SILK_RGB  # unchecked silk is still rendered


def test_rendered_board_clips_to_the_cut_and_skips_unselected_files(
    qtbot, fixture_image_path, tmp_path
):
    win = MainWindow()
    qtbot.addWidget(win)
    win.load_image(fixture_image_path)
    copper = win.add_layer(LayerType.COPPER)
    win.inspector.apply_color(COPPER_COLOR)
    win.set_layer_visible(copper.id, False)
    cut = win.add_layer(LayerType.CUT)
    win.inspector.apply_color(BOARD_COLOR)
    cut.smoothness = 0
    win.recompute_layer(cut)

    written = win.export_images(tmp_path, "card", [cut.id], render=True)
    assert {path.name for path in written} == {"card-Board_outline.png", "card-PCB.png"}

    outline = _open(tmp_path / "card-Board_outline.png")
    assert outline[20, 20, 3] == 0  # interior of the board is not filled
    assert outline[0, 0, 3] == 0
    opaque = outline[:, :, 3] > 0
    assert opaque.any()
    assert np.all(outline[opaque][:, :3] == LAYER_TINTS[LayerType.CUT])

    rendered = _open(tmp_path / "card-PCB.png")
    assert rendered[0, 0, 3] == 0
    assert tuple(rendered[20, 20, :3]) == SOLDERMASK_RGB
    assert tuple(rendered[40, 40, :3]) == COVERED_COPPER_RGB  # hidden copper is still on the board


def test_a_layer_named_like_the_render_gets_its_own_file(qtbot, fixture_image_path, tmp_path):
    win = MainWindow()
    qtbot.addWidget(win)
    win.load_image(fixture_image_path)
    copper = win.add_layer(LayerType.COPPER)
    win.inspector.apply_color(COPPER_COLOR)
    copper.name = "PCB"
    written = win.export_images(tmp_path, "card", [copper.id], render=True)
    assert {path.name for path in written} == {"card-PCB_2.png", "card-PCB.png"}
    assert tuple(_open(tmp_path / "card-PCB.png")[40, 40, :3]) == COVERED_COPPER_RGB
    assert tuple(_open(tmp_path / "card-PCB_2.png")[40, 40, :3]) == LAYER_TINTS[LayerType.COPPER]


def test_export_keeps_every_copper_layer_and_opens_the_mask_over_it(qtbot, tmp_path):
    """Two copper layers and a separate opening survive export.

    The opening does not cover the copper. Front and back are separate
    pictures, and each Gerber file is the union of that type and side.
    """
    image = np.zeros((40, 60, 4), dtype=np.uint8)
    image[..., 3] = 255
    image[..., :3] = (255, 255, 255)
    image[5:16, 5:16, :3] = (200, 40, 40)
    image[5:16, 30:46, :3] = (20, 20, 180)
    image[22:34, 5:26, :3] = (40, 180, 40)
    image[22:32, 40:55, :3] = (0, 170, 170)
    path = tmp_path / "art.png"
    Image.fromarray(image, "RGBA").save(path)

    win = MainWindow()
    qtbot.addWidget(win)
    win.load_image(path)
    win.add_layer(LayerType.COPPER)
    win.inspector.apply_color((200, 40, 40))
    win.add_layer(LayerType.COPPER)
    win.inspector.apply_color((20, 20, 180))
    win.add_layer(LayerType.MASK)
    win.inspector.apply_color((40, 180, 40))
    back = win.add_layer(LayerType.COPPER)
    win.inspector.apply_color((0, 170, 170))
    back.side = Side.BACK
    win.flush_recompute()

    written = {path.name: path for path in win.export_images(tmp_path, "card", [], render=True)}
    assert set(written) == {"card-PCB-Front.png", "card-PCB-Back.png"}
    front = np.array(Image.open(written["card-PCB-Front.png"]))
    back_image = np.array(Image.open(written["card-PCB-Back.png"]))
    assert tuple(front[10, 10, :3]) == COVERED_COPPER_RGB
    assert tuple(front[10, 38, :3]) == COVERED_COPPER_RGB
    assert tuple(front[28, 12, :3]) == BARE_RGB
    assert tuple(front[27, 48, :3]) == SOLDERMASK_RGB  # back copper stays on the back picture
    assert tuple(back_image[27, 48, :3]) == COVERED_COPPER_RGB  # artwork stays where it was drawn
    assert tuple(back_image[27, 11, :3]) == SOLDERMASK_RGB
    assert tuple(back_image[10, 10, :3]) == SOLDERMASK_RGB
    assert tuple(front[0, 0, :3]) == SOLDERMASK_RGB

    layer_png = np.array(Image.open(win.export_images(tmp_path, "layers", [back.id], False)[0]))
    assert layer_png[27, 48, 3] == 255
    assert layer_png[27, 11, 3] == 0

    gerbers = win.export_gerbers(tmp_path, "card", 30.0, 20.0)
    by_suffix = {file.suffix: file for file in gerbers}
    assert set(by_suffix) == {".gtl", ".gts", ".gbl"}
    height, width = front.shape[:2]
    mask = rasterize(read_regions(by_suffix[".gts"], width, height, 30.0, 20.0), width, height)
    front = rasterize(read_regions(by_suffix[".gtl"], width, height, 30.0, 20.0), width, height)
    back_cu = rasterize(read_regions(by_suffix[".gbl"], width, height, 30.0, 20.0), width, height)
    expect_front = np.zeros((height, width), dtype=bool)
    opening = np.zeros((height, width), dtype=bool)
    for layer in win.project.layers:
        if layer.side != Side.FRONT:
            continue
        on = win.masks[layer.id] > 0
        if layer.layer_type == LayerType.COPPER:
            expect_front |= on
        elif layer.layer_type == LayerType.MASK:
            opening |= on
    assert mismatch(opening.astype(np.uint8) * 255, mask) == 0
    assert mismatch(expect_front.astype(np.uint8) * 255, front) == 0
    assert not np.any(mask & expect_front)
    assert mismatch(np.fliplr(win.masks[back.id]), back_cu) == 0
    assert not np.any(mask & (win.masks[back.id] > 0))


def test_exported_back_picture_mirrors_only_the_cut(qtbot, tmp_path):
    """The back render keeps copper in place and flips an asymmetric outline."""
    cut_color = (12, 90, 40)
    back_color = (0, 170, 170)
    front_color = (200, 40, 40)
    image = np.zeros((20, 30, 4), dtype=np.uint8)
    image[..., 3] = 255
    image[..., :3] = (255, 255, 255)
    image[:, :18, :3] = cut_color
    image[8:12, 14:15, :3] = back_color
    image[2:4, 2:4, :3] = front_color
    Image.fromarray(image, "RGBA").save(tmp_path / "art.png")

    win = MainWindow()
    qtbot.addWidget(win)
    win.load_image(tmp_path / "art.png")
    cut = win.add_layer(LayerType.CUT)
    win.inspector.apply_color(cut_color)
    front = win.add_layer(LayerType.COPPER)
    win.inspector.apply_color(front_color)
    back = win.add_layer(LayerType.COPPER)
    win.inspector.apply_color(back_color)
    back.side = Side.BACK
    for layer in (cut, front, back):
        layer.smoothness = 0
        layer.close_radius = 0
        layer.min_island = 0
        layer.tolerance = 0
    win.flush_recompute()

    written = {path.name: path for path in win.export_images(tmp_path, "card", [back.id], True)}
    front_image = np.array(Image.open(written["card-PCB-Front.png"]))
    back_image = np.array(Image.open(written["card-PCB-Back.png"]))
    assert front_image[2, 0, 3] == 255 and back_image[2, 0, 3] == 0
    assert front_image[2, 25, 3] == 0 and back_image[2, 25, 3] == 255
    assert tuple(back_image[9, 14, :3]) == COVERED_COPPER_RGB
    assert tuple(back_image[9, 15, :3]) == SOLDERMASK_RGB
    layer_png = np.array(Image.open(written["card-Copper_2.png"]))
    assert layer_png[9, 14, 3] == 255
    assert layer_png[9, 15, 3] == 0


def test_export_images_refuses_a_layer_without_a_mask(qtbot, fixture_image_path, tmp_path):
    win = MainWindow()
    qtbot.addWidget(win)
    win.load_image(fixture_image_path)
    bare = win.add_layer(LayerType.COPPER)
    out = tmp_path / "out"
    with pytest.raises(ExportError, match="no mask"):
        win.export_images(out, "card", [bare.id], render=False)
    assert not out.exists()

    with pytest.raises(ExportError, match="Nothing to render"):
        win.export_images(out, "card", [], render=True)
    assert not out.exists()


def test_render_leaves_an_inner_cutout_transparent():
    cut = combine_cut_outlines([box(2, 2, 58, 38), box(22, 14, 38, 26)])
    image = render_pcb(40, 60, [], cut_polygon=cut)
    assert image[8, 10, 3] == 255
    assert tuple(image[8, 10, :3]) == SOLDERMASK_RGB
    assert image[20, 30, 3] == 0
    assert image[0, 0, 3] == 0


def test_an_inner_cut_is_a_hole_in_the_gerber_and_the_rendered_board(qtbot, tmp_path):
    """A second board outline inside the first is milled out, not filled in."""
    board = (12, 90, 40)
    hole = (220, 30, 30)
    image = np.zeros((40, 60, 4), dtype=np.uint8)
    image[..., 3] = 255
    image[..., :3] = (255, 255, 255)
    image[4:36, 4:56, :3] = board
    image[14:26, 22:38, :3] = hole
    path = tmp_path / "board.png"
    Image.fromarray(image, "RGBA").save(path)

    win = MainWindow()
    qtbot.addWidget(win)
    win.load_image(path)
    outer = win.add_layer(LayerType.CUT)
    win.inspector.apply_color(board)
    inner = win.add_layer(LayerType.CUT)
    win.inspector.apply_color(hole)
    for cut in (outer, inner):
        cut.smoothness = 0
        cut.close_radius = 0
        cut.min_island = 0
    win.flush_recompute()

    rendered = np.array(Image.open(win.export_images(tmp_path, "card", [], render=True)[0]))
    assert rendered[8, 10, 3] == 255
    assert tuple(rendered[8, 10, :3]) == SOLDERMASK_RGB
    assert rendered[20, 30, 3] == 0
    assert rendered[0, 0, 3] == 0

    gerbers = win.export_gerbers(tmp_path, "card", 30.0, 20.0)
    outline = next(file for file in gerbers if file.suffix == ".gm1")
    starts = [line for line in outline.read_text().splitlines() if line.endswith("D02*")]
    assert len(starts) == 2
