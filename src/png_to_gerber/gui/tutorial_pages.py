"""Pages for the startup tutorial.

The help window documents the same subjects in full. Links use topic: ids;
the tutorial asks the main window to open that article.
"""

from __future__ import annotations

from .guide_html import bullets, link, note, numbered, stack_diagram

TUTORIAL_STEPS: tuple[tuple[str, str], ...] = (
    (
        "Overview",
        "<h2>Overview</h2>"
        "<p>PNG to Gerber converts colors in a source image into Gerber files "
        "for PCB fabrication: copper, solder-mask openings, silkscreen, and a "
        "board outline (Edge.Cuts).</p>"
        "<p>A layer matches one color in the image, or is painted directly. "
        "Export writes one Gerber file for each layer type and board side that "
        "has visible artwork. The output is artwork and a board profile. It is "
        "not a routed or DRC-checked circuit.</p>"
        + note(
            "<p><b>Don't show on startup</b> keeps this window closed at launch. "
            "Help &gt; Tutorial opens it again. Help &gt; Help Topics, or F1, "
            "opens the reference.</p>"
        ),
    ),
    (
        "Board stack",
        "<h2>Board stack</h2>"
        "<p>A fabricated board is built in this order, from the legend ink down "
        "to the substrate:</p>"
        + stack_diagram()
        + "<p>Add Layer offers the same four types. Copper, silkscreen, and the "
        "cut are drawn as the regions that should be present. A solder mask "
        "opening is the region where the solder mask is removed. The mask film "
        "itself is not a layer in this program; it covers the board everywhere "
        "an opening does not.</p>"
        + bullets(
            [
                "<b>Copper</b> is the metal foil.",
                "<b>Solder mask opening</b> removes the solder mask. Overlapping copper is exposed.",
                "<b>Silkscreen</b> is the legend ink, usually white.",
                "<b>Cut (board outline)</b> is the milled profile, written to Edge.Cuts.",
            ]
        ),
    ),
    (
        "Exposed copper",
        "<h2>Exposed copper</h2>"
        "<p>A solder mask opening exposes copper only where the two regions overlap.</p>"
        + bullets(
            [
                "<b>Overlap.</b> The copper is exposed. In the rendered board image this region is bright gold.",
                "<b>Copper with no opening.</b> The solder mask covers the copper. The rendered image shows a lighter green.",
                "<b>Opening with no copper.</b> The opening reveals bare laminate, shown in tan.",
                "<b>Silkscreen.</b> Drawn after copper and mask, in white in the rendered image. It covers whatever is beneath it.",
            ]
        )
        + "<p>Assigning the same source color to the copper layer and the solder "
        "mask opening makes the two regions match, so that copper is fully "
        "exposed. Different colors are appropriate when the opening should be "
        "smaller or larger than the copper. Copper that extends past the opening "
        "stays under the mask. An opening that extends past the copper shows "
        "laminate.</p>"
        + note(
            "<p>Canvas tints identify layer types while editing. Orange is copper, "
            "green is a solder mask opening, light blue is silkscreen, and red is "
            "the outline. File &gt; Export &gt; Export Image, with <b>Export a fully "
            "rendered PCB image</b> selected, draws the fabrication colors.</p>"
        )
        + f"<p>The full rules are in {link('expose-copper', 'Solder mask openings')}.</p>",
    ),
    (
        "Workflow",
        "<h2>Workflow</h2>"
        + numbered(
            [
                "<b>File &gt; Add Image</b> (Ctrl+I). Transparent pixels are excluded from color matching. PNG, JPEG, BMP, GIF, and WebP are accepted.",
                "Select the base image and enable <b>Remove background</b> when the border color should not become artwork. That color, grown inward through connected pixels, becomes transparent, and the image is cropped to the remaining artwork.",
                "Enable <b>Flatten colors</b> when the source contains many similar shades. The image is reduced to a small set of brightness buckets. Artwork that is already flat does not need this step.",
                "<b>Add Layer &gt; Copper.</b> Use <b>Eyedropper</b> and click the copper color. The orange tint is the match.",
                "<b>Add Layer &gt; Solder mask opening.</b> Assign the color of the region that should be free of solder mask. Copper is exposed where this region overlaps the copper.",
                "<b>Add Layer &gt; Silkscreen</b> for legend ink.",
                "<b>Add Layer &gt; Cut (board outline).</b> The matched region must trace as one closed perimeter. The canvas draws it in red.",
                "<b>File &gt; Board Settings.</b> Enter the width in millimeters. <b>Lock aspect ratio to image</b> preserves the source proportions. 25.4 mm equals 1 inch.",
                "<b>File &gt; Export &gt; Gerber ZIP</b> (Ctrl+Shift+E). Review the archive in the KiCad Gerber Viewer before fabrication.",
            ]
        )
        + "<p>If anti-aliased edges are omitted, increase <b>Tolerance</b> on that "
        "layer. Tolerance accepts pixels within a perceptual distance of the "
        "target color.</p>",
    ),
    (
        "Workspace",
        "<h2>Workspace</h2>"
        + bullets(
            [
                "<b>Left toolbar.</b> Pan, Move, and the paint tools. Scroll to zoom. Brush Size sets the diameter for the brush, line, rectangle, and eraser. The color button applies only while a base image is selected.",
                "<b>Canvas.</b> The source image with layer tints. The checker marks transparent pixels, one square per image pixel.",
                "<b>Checker opacity.</b> On the main toolbar. It starts at 50%. At 0% the checker is a flat dark field.",
                "<b>Layer list.</b> The eye toggles visibility without changing the selection. Double-click a layer name to rename it. Add Layer, Generate negative, Duplicate, Delete, Up, and Down are above the list.",
                "<b>Inspector.</b> Parameters for the selected layer, or image options for the selected base image.",
                "<b>File</b> covers the project, images, board size, and export. <b>View</b> shows or hides the selected base image. <b>Help</b> opens this tutorial and the reference.",
            ]
        )
        + "<p>Up and Down reorder layers within one image. Order in the list does "
        "not change exposure. Exposure is the overlap of copper and solder mask "
        "openings, evaluated separately on the front and on the back.</p>",
    ),
    (
        "Fabrication",
        "<h2>Before fabrication</h2>"
        + bullets(
            [
                "Export a rendered image with <b>Export a fully rendered PCB image</b>. Bright gold is exposed copper, lighter green is copper under solder mask, tan is bare laminate, and white is silkscreen.",
                "A hidden layer is omitted from the Gerber files. The rendered image still includes every layer that has a mask, so compare the two after checking the eye icons.",
                "Back copper, solder mask, and silkscreen are mirrored left to right, in the editor and in the Gerber files, so the artwork reads correctly from the back of the board. The outline is not mirrored.",
                "The Gerber output is artwork and a board profile. Review it in the KiCad Gerber Viewer before sending it for fabrication.",
            ]
        )
        + "<p>The reference is Help &gt; Help Topics, or F1. "
        f"{link('before-you-order', 'Fabrication review')} is the corresponding article.</p>"
        + note(
            "<p><b>Don't show on startup</b> keeps this window closed at the next launch. "
            "Help &gt; Tutorial opens it.</p>"
        ),
    ),
)
