"""Reference articles for PNG to Gerber.

Each article is independent. Links open another article in the help window.
Search matches the title, the summary, and the body.
"""

from __future__ import annotations

from dataclasses import dataclass

from .guide_html import bullets, link, note, numbered, see_also, stack_diagram

SECTIONS = (
    "Overview",
    "Board construction",
    "Images",
    "Layers",
    "Editing",
    "Projects and export",
)


@dataclass(frozen=True)
class Topic:
    id: str
    title: str
    section: str
    summary: str
    body: str

    @property
    def search_text(self) -> str:
        raw = f"{self.section} {self.title} {self.summary} {self.body}"
        text = []
        skipping = False
        for character in raw:
            if character == "<":
                skipping = True
            elif character == ">":
                skipping = False
                text.append(" ")
            elif not skipping:
                text.append(character)
        return " ".join("".join(text).split()).lower()


def _build() -> tuple[Topic, ...]:
    return (
        Topic(
            id="what-this-is",
            title="Overview",
            section="Overview",
            summary="Image colors become Gerber copper, solder mask, silkscreen, and a board outline.",
            body=(
                "<p>PNG to Gerber converts a source image into Gerber X2 files for "
                "PCB fabrication. A layer takes one color from that image, or is "
                "painted directly, and is assigned to copper, a solder mask opening, "
                "silkscreen, or the board outline.</p>"
                "<p>Export groups visible artwork by type and by side, and writes one "
                "file for each group that contains geometry. The files describe "
                "artwork and a board profile. They are not a netlist, and they are "
                "not checked by a design-rule pass.</p>"
                f"<p>A complete pass from an image to an archive is in {link('first-board', 'Workflow')}. "
                f"Terms used in the interface and in the files are in {link('words', 'Terminology')}.</p>"
                + see_also(
                    [
                        ("first-board", "Workflow"),
                        ("the-stack", "Board stack"),
                        ("expose-copper", "Solder mask openings"),
                        ("words", "Terminology"),
                    ]
                )
            ),
        ),
        Topic(
            id="first-board",
            title="Workflow",
            section="Overview",
            summary="From a source image to a Gerber archive.",
            body=(
                "<p>Flat-color artwork can be masked directly. A photograph, or any "
                "image with many neighboring shades, should be flattened first so "
                "each layer has a stable target color.</p>"
                + numbered(
                    [
                        "<b>File &gt; Add Image</b> (Ctrl+I). PNG, JPEG, BMP, GIF, and WebP are accepted. Fully transparent pixels never match a layer color.",
                        "Select the base-image row and enable <b>Remove background</b> when the border color should be excluded. The connected border region becomes transparent and the image is cropped to the remaining artwork.",
                        "Enable <b>Flatten colors</b> on that row when the source needs fewer colors. Skip this for artwork that is already flat.",
                        "<b>Add Layer &gt; Copper.</b> Choose the target with the eyedropper, the color dialog, a hex value, or an image-color swatch. The canvas tint shows the match.",
                        "<b>Add Layer &gt; Solder mask opening.</b> Assign the region where the solder mask should be removed. Copper is exposed only where this region overlaps the copper.",
                        "<b>Add Layer &gt; Silkscreen</b> for legend ink.",
                        "<b>Add Layer &gt; Cut (board outline).</b> The layer must trace as one closed perimeter.",
                        "<b>File &gt; Board Settings.</b> Set the width in millimeters. With <b>Lock aspect ratio to image</b> enabled, the height follows the canvas. 25.4 mm equals 1 inch. The width field starts at 50 mm.",
                        "<b>File &gt; Export &gt; Gerber ZIP</b> (Ctrl+Shift+E). Review the archive in the KiCad Gerber Viewer before fabrication.",
                    ]
                )
                + "<p>Increase Tolerance when anti-aliased edges of the target color "
                "are omitted. Parameter reference starts at "
                f"{link('matching', 'Tolerance and gap closing')}.</p>"
                + see_also(
                    [
                        ("expose-copper", "Solder mask openings"),
                        ("adding-images", "Adding and replacing images"),
                        ("export-gerber", "Gerber export"),
                        ("before-you-order", "Fabrication review"),
                    ]
                )
            ),
        ),
        Topic(
            id="words",
            title="Terminology",
            section="Overview",
            summary="Terms used by the interface and by the Gerber files.",
            body=(
                bullets(
                    [
                        "<b>PCB.</b> Printed circuit board. This program produces the artwork and the outline for fabrication.",
                        "<b>Copper.</b> The metal foil. Its appearance depends on the surface finish ordered from the fabricator.",
                        "<b>Solder mask.</b> The polymer coating over the copper, commonly green. This program does not draw the film. It draws the openings in it.",
                        "<b>Solder mask opening.</b> A region where the solder mask is removed. Copper is exposed only where an opening overlaps it.",
                        "<b>Silkscreen.</b> Legend ink printed above the solder mask, commonly white. Gerber file function: Legend.",
                        "<b>Cut / board outline.</b> The milled profile, including internal cutouts. Exported as Edge.Cuts.",
                        "<b>Layer.</b> One mask in the project: a color match, a negative of other layers, or painted pixels, with a type and, except for a cut, a side.",
                        "<b>Base image.</b> A source image. Its layers are listed beneath its row.",
                        "<b>Gerber.</b> The fabrication format written on export, Gerber X2, millimeters, absolute 4.6 coordinates.",
                        "<b>Front and back.</b> The two faces of the board. Back artwork is mirrored left to right.",
                        "<b>KiCad Gerber Viewer.</b> The viewer these files are written for. It identifies each file from its X2 attributes.",
                    ]
                )
                + see_also(
                    [
                        ("the-stack", "Board stack"),
                        ("expose-copper", "Solder mask openings"),
                    ]
                )
            ),
        ),
        Topic(
            id="the-stack",
            title="Board stack",
            section="Board construction",
            summary="Copper, solder mask, silkscreen, and the milled outline.",
            body=(
                "<p>From the legend ink down to the substrate, a finished board is:</p>"
                + stack_diagram()
                + "<p>Add Layer creates one of four types. Copper, silkscreen, and the "
                "cut record where that feature is present. A solder mask opening "
                "records where the mask is absent. The mask covers the rest of the board.</p>"
                + bullets(
                    [
                        "<b>Copper</b> is the foil.",
                        "<b>Solder mask opening</b> removes the mask. Overlapping copper is exposed.",
                        "<b>Silkscreen</b> is the legend.",
                        "<b>Cut (board outline)</b> is the profile sent to Edge.Cuts.",
                    ]
                )
                + "<p>Layers of the same type and side are unioned on export. A pixel "
                "kept by any of them is present in that file. Cut layers are combined "
                f"separately; see {link('cut-outline', 'Board outline')}.</p>"
                + note(
                    "<p>A solder mask opening exposes copper only where the two regions "
                    "overlap. Up and Down change list order within one image. They do "
                    "not change the physical stack or which copper is exposed.</p>"
                )
                + see_also(
                    [
                        ("expose-copper", "Solder mask openings"),
                        ("preview-colors", "Preview colors"),
                        ("front-and-back", "Front and back"),
                    ]
                )
            ),
        ),
        Topic(
            id="expose-copper",
            title="Solder mask openings",
            section="Board construction",
            summary="The solder mask covers copper. An opening exposes copper only where the two overlap.",
            body=(
                "<p>Solder mask is the coating over the copper, commonly green. Where "
                "the coating is intact, the foil is covered. This program records the "
                "openings, the regions where that coating is removed. The layer type "
                "is <b>Solder mask opening</b>.</p>"
                "<p>A solder mask opening exposes copper only where the two regions overlap.</p>"
                + bullets(
                    [
                        "<b>Copper and an opening occupy the same pixels.</b> The copper is exposed. In the rendered board image the region is bright gold.",
                        "<b>Copper with no opening over it.</b> The mask remains. The foil is still on the board. The rendered image shows a lighter green, copper read through the mask.",
                        "<b>An opening with no copper under it.</b> The mask is removed and there is no foil. The rendered image shows bare laminate, in tan.",
                        "<b>Silkscreen.</b> Printed after the mask and copper, so it covers both. The rendered image draws it in white.",
                    ]
                )
                + "<p>When the exposed copper and the opening are the same shape, give "
                "both layers the same target color. When they differ, assign the foil "
                "color to copper and the unmasked region to the opening. Copper outside "
                "the opening stays covered. An opening outside the copper shows laminate.</p>"
                "<p>All copper layers on one side are unioned before the comparison, "
                "and all openings on that side are unioned. Front and back are compared "
                "independently. A front opening does not expose back copper.</p>"
                + note(
                    "<p>List order does not select which copper is exposed. The rendered "
                    "image always uses the same order: solder mask, lighter green where "
                    "copper lies under that mask, bright gold where an opening exposes "
                    "copper, tan where an opening has no copper, then white silkscreen.</p>"
                )
                + "<p>During editing, tints identify layer type. Orange is copper, green "
                "is a solder mask opening, light blue is silkscreen, and red is the "
                "outline. Fabrication colors appear only in the rendered image. See "
                f"{link('preview-colors', 'Preview colors')}.</p>"
                + "<p>The solder-mask Gerber is negative polarity: the drawn shapes are "
                "the openings. Fabrication readers and KiCad treat those shapes as "
                "mask removed, not as the mask film.</p>"
                + see_also(
                    [
                        ("the-stack", "Board stack"),
                        ("preview-colors", "Preview colors"),
                        ("choosing-a-color", "Layer color"),
                        ("export-pictures", "Image export"),
                    ]
                )
            ),
        ),
        Topic(
            id="front-and-back",
            title="Front and back",
            section="Board construction",
            summary="Back artwork is mirrored left to right. The outline is not.",
            body=(
                "<p>Copper, solder mask openings, and silkscreen each have a Side "
                "setting, Front or Back. A cut layer has no side. The outline is the "
                "profile of the whole board.</p>"
                "<p>Back artwork is mirrored left to right. A feature on the left of "
                "the source image is on the right when the finished board is viewed "
                "from the back. The editor draws a back layer already mirrored, and "
                "the Gerber file for that layer is mirrored the same way. The Edge.Cuts "
                "file is not mirrored.</p>"
                "<p>A base image also has a Side setting, shown when its row is "
                "selected. Back mirrors that image the same way a back layer is "
                "mirrored, so the artwork stays aligned with that face.</p>"
                "<p>Front and back are separate files. A design that uses only the "
                "front produces no back files. Openings expose copper only on the "
                "side they share.</p>"
                + see_also(
                    [
                        ("expose-copper", "Solder mask openings"),
                        ("export-gerber", "Gerber export"),
                        ("several-images", "Multiple images"),
                    ]
                )
            ),
        ),
        Topic(
            id="preview-colors",
            title="Preview colors",
            section="Board construction",
            summary="Canvas tints identify layer type. The rendered image uses fabrication colors.",
            body=(
                "<p>The canvas draws the source image with a tint for each layer. The "
                "tints distinguish layer types. They are not the colors of the finished board.</p>"
                + bullets(
                    [
                        "<b>Orange</b> is copper.",
                        "<b>Green</b> is a solder mask opening, meaning mask removed, not the mask film.",
                        "<b>Light blue</b> is silkscreen. Fabrication ink is commonly white; the tint keeps the legend visible over the source.",
                        "<b>Red</b> is the cut perimeter.",
                    ]
                )
                + "<p>The tints are partially transparent, so the source remains visible. "
                "The eye icon hides a layer without deleting it.</p>"
                "<p><b>File &gt; Export &gt; Export Image</b>, with <b>Export a fully "
                "rendered PCB image</b> enabled, composites the board in a fixed order:</p>"
                + bullets(
                    [
                        "The board field is dark green solder mask.",
                        "Copper with no opening becomes a lighter green.",
                        "Copper overlapped by an opening becomes bright gold. That is exposed copper.",
                        "An opening with no copper becomes tan bare laminate.",
                        "Silkscreen is drawn last, in white.",
                        "Pixels outside the outline, including a cutout, are transparent.",
                    ]
                )
                + "<p>The rendered image includes every layer that has a mask, including "
                "layers left unchecked in the dialog and layers hidden in the editor. "
                "Gerber export omits a layer whose eye is off.</p>"
                + note(
                    "<p>The rendered green, gold, and white are the conventional mask, "
                    "finish, and legend colors. The fabricator’s mask color, legend "
                    "color, and surface finish are specified when the board is ordered. "
                    "This program does not write those choices into the Gerber files.</p>"
                )
                + see_also(
                    [
                        ("expose-copper", "Solder mask openings"),
                        ("export-pictures", "Image export"),
                        ("canvas-view", "Canvas"),
                    ]
                )
            ),
        ),
        Topic(
            id="adding-images",
            title="Adding and replacing images",
            section="Images",
            summary="Add Image appends a source. Open Image replaces the selected source and keeps its layers.",
            body=(
                "<p><b>File &gt; Add Image</b> (Ctrl+I) adds another source and lists "
                "it as its own row. Layers created while that row is current are nested "
                "under it.</p>"
                "<p><b>File &gt; Open Image</b> (Ctrl+O) replaces the source selected in "
                "the list and keeps that source’s layers. <b>Open / replace image</b> "
                "on the base-image panel performs the same replacement.</p>"
                "<p>Sources may differ in size. They share one canvas, aligned at the "
                "top left until one is moved. The canvas is as wide as the widest "
                "extent and as tall as the tallest. Board dimensions in millimeters "
                "map onto that canvas. Where sources overlap, a later image is drawn "
                "over an earlier one.</p>"
                "<p>Fully transparent pixels never match a layer color. JPEG has no "
                "transparency, so a JPEG border remains a real color until background "
                "removal clears it.</p>"
                "<p><b>Remove image</b> deletes that source and the layers nested under it.</p>"
                "<p>If the project has unsaved changes, replacing an image asks whether "
                "to save, discard, or cancel.</p>"
                + see_also(
                    [
                        ("several-images", "Multiple images"),
                        ("remove-background", "Remove background"),
                        ("projects", "Projects and undo"),
                    ]
                )
            ),
        ),
        Topic(
            id="several-images",
            title="Multiple images",
            section="Images",
            summary="Each source keeps its own side, background removal, flattening, and layers.",
            body=(
                "<p>With one source, the row is titled Base image. With more than one, "
                "each row shows its file name. New layers are added under the source "
                "that owns the current row.</p>"
                "<p>Each source stores its own side, visibility, background removal, "
                "background tolerance, and flatten settings. Editing one source does "
                "not change the others.</p>"
                "<p>Move, on the left toolbar, is available when a base-image row is "
                "selected. It translates that image and snaps to the centers and edges "
                "of the other images. The offset cannot be negative. Esc cancels a drag "
                "in progress. Painted mask pixels on that image’s layers move with it.</p>"
                "<p>A base row cannot be reordered or duplicated. Remove it from the "
                "base-image panel.</p>"
                "<p>On export, visible copper, openings, and silkscreen of the same "
                "type and side are unioned across every source. Visible cut layers "
                "from every source are combined into one Edge.Cuts file.</p>"
                + see_also(
                    [
                        ("moving-image", "Moving an image"),
                        ("adding-images", "Adding and replacing images"),
                        ("board-size", "Board size"),
                    ]
                )
            ),
        ),
        Topic(
            id="canvas-view",
            title="Canvas",
            section="Images",
            summary="Zoom, pan, and the transparency checker.",
            body=(
                "<p>Pan drags the view. The wheel zooms toward the pointer. The view "
                "extends past the artwork, so an edge can be placed in the middle of "
                "the window.</p>"
                "<p>While a paint tool is active, middle-drag pans. Clicking the active "
                "paint tool again, or clicking Pan, returns left-drag to panning.</p>"
                "<p>The checker behind the image marks transparent pixels. Each square "
                "is one image pixel, so a single stray pixel interrupts the pattern. "
                "<b>Checker opacity</b> on the main toolbar sets the contrast. It starts "
                "at 50%. At 0% the field is a flat dark color.</p>"
                "<p><b>View &gt; Show base image</b> toggles the selected source. The "
                "eye on its row does the same. Hiding the source leaves its layers in "
                "place. <b>Compare original</b>, used with Flatten colors, can display "
                "the pre-flatten image even when the eye is off. Masks continue to use "
                "the flattened image.</p>"
                "<p>Zoom, pan, the current tool, and brush size are view state. Undo "
                "does not change them.</p>"
                + see_also(
                    [
                        ("paint-tools", "Paint tools"),
                        ("preview-colors", "Preview colors"),
                        ("flatten-colors", "Flatten colors"),
                    ]
                )
            ),
        ),
        Topic(
            id="remove-background",
            title="Remove background",
            section="Images",
            summary="Clears the connected border color, then crops to the remaining artwork.",
            body=(
                "<p>Select the base image and enable <b>Remove background</b>. The "
                "border color is cleared wherever it can be reached from the border "
                "through 4-connected pixels within the tolerance. The image is then "
                "cropped to the remaining artwork. A locked board aspect follows the "
                "cropped size.</p>"
                "<p>The same color is kept where artwork encloses it: the counter of "
                "a letter, or a hole inside a shape. Only the region connected to the "
                "border is removed.</p>"
                "<p><b>Background tolerance</b> is the maximum difference from the "
                "border color, from 0 to 100. The default is 12. Increase it when a "
                "soft border remains. Decrease it when artwork is being cleared.</p>"
                "<p>Clear the checkbox to restore the original image. Masks are rebuilt "
                "either way. Each source stores its own setting.</p>"
                "<p>Fully transparent pixels never match a layer color, so a removed "
                "background cannot become copper, an opening, silkscreen, or a cut.</p>"
                + see_also(
                    [
                        ("flatten-colors", "Flatten colors"),
                        ("matching", "Tolerance and gap closing"),
                        ("adding-images", "Adding and replacing images"),
                    ]
                )
            ),
        ),
        Topic(
            id="flatten-colors",
            title="Flatten colors",
            section="Images",
            summary="Reduces the image to brightness buckets after background removal.",
            body=(
                "<p>Select the base image and enable <b>Flatten colors</b>. The image "
                "is quantized to between 2 and 12 colors by brightness. The operation "
                "runs after background removal, so transparent pixels stay transparent. "
                "Quantizing gives a layer a single target color when the source contains "
                "a continuous range of shades.</p>"
                "<p>The bar is the brightness range. The histogram shows where pixels "
                "fall. Colored segments are the buckets, and the notches are the "
                "boundaries. Drag a notch to move a boundary. A notch cannot cross "
                "its neighbors.</p>"
                + bullets(
                    [
                        "<b>Colors</b> is the bucket count, from 2 to 12. The default is 4.",
                        "<b>Auto-place cutoffs</b> puts the boundaries between the strongest brightness peaks.",
                        "<b>Reset to even spacing</b> spaces the boundaries evenly and keeps colors already chosen.",
                        "Each swatch starts as the average of the pixels in that bucket. An empty bucket is a gray at the midpoint of its range. Click a swatch to assign a color. Right-click a swatch to restore the average.",
                        "<b>Edge smooth</b> runs from 0 to 5. It reduces speckle and jagged anti-aliased edges without introducing colors.",
                        "<b>Compare original</b> shows the image from before flattening, including when the eye is off. Masks continue to use the flattened image.",
                    ]
                )
                + "<p>Clear <b>Flatten colors</b> to restore the source colors. Each "
                "image stores its own settings. Pixels painted onto the base image are "
                "applied after flattening, so the painted color is the color the layers match.</p>"
                + see_also(
                    [
                        ("remove-background", "Remove background"),
                        ("choosing-a-color", "Layer color"),
                        ("paint-tools", "Paint tools"),
                    ]
                )
            ),
        ),
        Topic(
            id="layer-list",
            title="Layer list",
            section="Layers",
            summary="Sources are rows. Layers generated from a source are nested under it.",
            body=(
                "<p>The list is the project. Select a layer to edit its mask. Select "
                "a base image to edit that source. The panel below the list follows "
                "the current row.</p>"
                "<p>The eye shows or hides a row without changing the selection. A "
                "hidden layer remains in the project and is omitted from Gerber export. "
                "Hiding a base image hides that source and leaves its layers in place.</p>"
                + bullets(
                    [
                        "<b>Add Layer</b> creates Copper, Solder mask opening, Silkscreen, or Cut (board outline), nested under the source that owns the current row. Default names are Copper 1, Mask opening 1, Silkscreen 1, and Board outline for the first cut.",
                        "<b>Double-click</b> a layer name to rename it. A base row title is fixed.",
                        "<b>Duplicate</b> copies the selected layer, including a negative’s sources, and places the copy directly below the original.",
                        "<b>Delete</b> removes the selected layer. If a negative listed that layer as a source, the source is removed. A negative with no remaining sources is deleted. A base row has no Delete button; use Remove image.",
                        "<b>Up</b> and <b>Down</b> move the selected layer among the layers of the same source. Keyboard arrows change the selection only. They do not reorder layers, and list order does not change copper exposure.",
                        "<b>Ctrl-click</b> or <b>Shift-click</b> selects multiple layers, including layers from different sources. Generate negative uses that selection.",
                    ]
                )
                + "<p><b>Type</b> on the selected layer switches it among copper, solder "
                "mask opening, silkscreen, and cut. A cut has no Side control.</p>"
                + see_also(
                    [
                        ("choosing-a-color", "Layer color"),
                        ("invert-negative", "Invert and negative layers"),
                        ("cut-outline", "Board outline"),
                    ]
                )
            ),
        ),
        Topic(
            id="choosing-a-color",
            title="Layer color",
            section="Layers",
            summary="Set the target with the eyedropper, the color dialog, a hex code, or an image swatch.",
            body=(
                "<p>A layer has no mask until it has a target color or painted pixels. "
                "With the layer selected, the Color row provides four inputs:</p>"
                + bullets(
                    [
                        "<b>Eyedropper.</b> Enable it and click a pixel. The layer takes that pixel’s color and the eyedropper turns off. A click outside the image leaves it enabled.",
                        "<b>Color button.</b> Opens the color dialog. The button reads Pick… until a color is set, then shows the color.",
                        "<b>Hex.</b> Enter #RRGGBB and leave the field. An example is #1E3CB4.",
                        "<b>Image colors.</b> Up to ten dominant colors of the working image. Click a swatch to use it. The tooltip reports the hex value and the pixel count.",
                    ]
                )
                + "<p>The stored color is RGB. Fully transparent pixels are excluded, "
                "so a removed background cannot match.</p>"
                "<p>The canvas tint updates to the pixels within tolerance. If the tint "
                "includes a neighboring color, lower Tolerance. If edges of the target "
                f"color are omitted, raise it. See {link('matching', 'Tolerance and gap closing')}.</p>"
                "<p>A negative layer has no target color. It is derived from its sources. "
                "Paint can still force pixels on or off.</p>"
                + see_also(
                    [
                        ("matching", "Tolerance and gap closing"),
                        ("expose-copper", "Solder mask openings"),
                        ("paint-tools", "Paint tools"),
                    ]
                )
            ),
        ),
        Topic(
            id="matching",
            title="Tolerance and gap closing",
            section="Layers",
            summary="Controls for anti-aliased edges, pinholes, small regions, and enclosed holes.",
            body=(
                "<p>Source pixels along an edge are blends of the two colors they "
                "separate. These controls define which of those pixels belong to the "
                "target color, and which small defects are removed.</p>"
                + bullets(
                    [
                        "<b>Tolerance</b> is the perceptual distance from the target color, from 0 to 150. The default is 35. Zero keeps a close match. A higher value includes anti-aliased edge pixels. A value high enough to reach a different color includes that color. Distance uses a perceptual metric, so colors that appear similar are treated as near.",
                        "<b>Gap closing</b> is a morphological closing radius in pixels, from 0 to 10. The default is 1. It fills pinholes and bridges small breaks left along anti-aliased edges. A large radius can join regions that should stay separate.",
                        "<b>Min island px</b> removes connected components smaller than that many pixels. The default is 4. Zero keeps every component. The same control applies to negative layers.",
                        "<b>Fill enclosed holes</b> fills background regions fully enclosed by the mask. A hole that connects to the outside of the shape is left open, which preserves counters such as the interior of a letter. The control is hidden on a cut layer and on a negative layer. A cut uses the outline settings instead.",
                    ]
                )
                + "<p>Edits recompute the mask after a short delay, so a slider drag is "
                "one operation. Painted pixels are applied after color matching, gap "
                "closing, and invert, and remain when those settings change.</p>"
                "<p>One slider drag is one undo step. A click on a spin box is its own step.</p>"
                + see_also(
                    [
                        ("choosing-a-color", "Layer color"),
                        ("paint-tools", "Paint tools"),
                        ("cut-outline", "Board outline"),
                    ]
                )
            ),
        ),
        Topic(
            id="invert-negative",
            title="Invert and negative layers",
            section="Layers",
            summary="Invert complements one layer. A negative is a new layer from the opaque pixels its sources do not cover.",
            body=(
                "<p><b>Invert</b> keeps the opaque pixels of that layer’s image which "
                "the layer does not cover. Transparent pixels stay empty. Invert does "
                "not fill the area outside the image. Select Invert again to clear it.</p>"
                "<p>A <b>negative</b> is a separate layer. Ctrl-click or Shift-click "
                "one or more layers, then choose a type from <b>Generate negative</b>: "
                "copper, solder mask opening, or silkscreen. A negative cannot be a "
                "cut. It is nested under the source that owns the current row.</p>"
                "<p>The negative covers opaque pixels of the source images that the "
                "selected layers do not cover. Transparent pixels are excluded. It "
                "updates when a source changes. <b>Negative of</b> lists the sources. "
                "Deleting a source removes it from the negative. A negative with no "
                "sources is deleted.</p>"
                "<p>A negative has no color, tolerance, or gap closing. Side, minimum "
                "island size, Invert, and paint still apply. Fill enclosed holes "
                "is not available on a negative.</p>"
                "<p>Use Invert for the complement of one layer inside its own image. "
                "Use a negative when the result should be the uncovered opaque pixels "
                "of one or more layers, including layers from different images.</p>"
                + see_also(
                    [
                        ("layer-list", "Layer list"),
                        ("matching", "Tolerance and gap closing"),
                        ("expose-copper", "Solder mask openings"),
                    ]
                )
            ),
        ),
        Topic(
            id="cut-outline",
            title="Board outline",
            section="Layers",
            summary="Each cut layer is one closed perimeter. Export combines them into Edge.Cuts.",
            body=(
                "<p><b>Add Layer &gt; Cut (board outline)</b> traces one closed "
                "perimeter from the target color, or from painted pixels. The canvas "
                "draws it in red. If the perimeter cannot be traced, the status bar "
                "reports the reason.</p>"
                + bullets(
                    [
                        "<b>Outer perimeter of the color</b> traces the exterior of the largest region. Interior holes in that region are discarded. The largest region is chosen by filled footprint, so a thin frame is preferred to a smaller solid region.",
                        "<b>Inner perimeter (inside the color)</b> traces the largest area the color encloses, such as the interior of a frame. The color must form a closed ring. If it does not, increase tolerance or gap closing, or use the outer perimeter. The status bar reports the missing enclosure.",
                        "<b>Cut smoothness</b> runs from 0 to 100. The default is 20. Zero follows the pixel steps. Higher values round steps and corners. If smoothing collapses the outline, the status bar reports that the smoothness should be lowered.",
                    ]
                )
                + "<p>A project may contain any number of cut layers. Each must be one "
                "contiguous perimeter. Export writes every visible perimeter into one "
                "Edge.Cuts file:</p>"
                + bullets(
                    [
                        "Perimeters that cross or share an edge are merged.",
                        "A perimeter that lies entirely inside another is a cutout. It is milled through the board and is transparent in the rendered image.",
                        "A perimeter inside that cutout remains an island.",
                        "Perimeters that do not touch stay separate contours.",
                    ]
                )
                + "<p>An interior hole in a single outer perimeter is not a cutout. Add "
                "a second cut layer whose perimeter lies inside the first.</p>"
                "<p>Export stops if a visible cut has no traced outline, and names that "
                "layer. A hidden cut is omitted. The outline in the Gerber file is not "
                "mirrored, including when the board has back artwork.</p>"
                "<p>Paint on a cut layer is included in the mask that is traced.</p>"
                + see_also(
                    [
                        ("the-stack", "Board stack"),
                        ("export-gerber", "Gerber export"),
                        ("paint-tools", "Paint tools"),
                    ]
                )
            ),
        ),
        Topic(
            id="paint-tools",
            title="Paint tools",
            section="Editing",
            summary="Paint edits a layer mask or the pixels of the selected base image.",
            body=(
                "<p>Select a layer to edit its mask. Select a base image to edit that "
                "image’s pixels. Tool names are on the button tooltips.</p>"
                + bullets(
                    [
                        "<b>Pan</b> drags the view. The wheel zooms.",
                        "<b>Move</b> translates the selected base image. It is hidden while a layer is selected. See Moving an image.",
                        "<b>Paintbrush</b> adds pixels along a drag.",
                        "<b>Straight line</b> draws from the press point to the release point. Ctrl constrains the line to 45-degree increments.",
                        "<b>Rectangle</b> takes two corners and draws the outline only. Ctrl constrains it to a square. Esc cancels an in-progress rectangle.",
                        "<b>Eraser</b> clears pixels along a drag.",
                        "<b>Fill</b> ignores brush size. On a layer, a click in an off region fills the connected off region. A click on a pixel that is already on does nothing. On a base image, a click replaces the connected pixels of that exact color.",
                    ]
                )
                + "<p><b>Brush Size</b> is the diameter in pixels for the brush, line, "
                "rectangle, and eraser. The range is 1 to 128 and the default is 1. "
                "Fill and Move do not use it.</p>"
                "<p>On a layer, paint forces pixels on and erase forces them off. The "
                "edits remain when tolerance, gap closing, or invert changes. A target "
                "color is not required. Painted pixels alone are sufficient for export.</p>"
                "<p>On a base image, the color button below Brush Size sets the paint "
                "color, including alpha. It is enabled only while a base image is "
                "selected. Erase sets pixels transparent. Painted base pixels are "
                "applied after background removal and flattening, so the painted color "
                "is the color layers match. Those pixels persist across later changes "
                "to background removal and flattening.</p>"
                "<p>Click the active paint tool again to return to Pan. One stroke, "
                "line, rectangle, or fill is one undo step.</p>"
                + see_also(
                    [
                        ("moving-image", "Moving an image"),
                        ("canvas-view", "Canvas"),
                        ("matching", "Tolerance and gap closing"),
                    ]
                )
            ),
        ),
        Topic(
            id="moving-image",
            title="Moving an image",
            section="Editing",
            summary="Move translates the selected base image and snaps it to the other images.",
            body=(
                "<p>Select a base-image row. Move appears under Pan. Drag to translate "
                "the image. It snaps to the centers and sides of the other images. The "
                "offset cannot be negative. Esc cancels the drag before release.</p>"
                "<p>Layers that belong to the image move with it, including pixels "
                "painted on those layers. Other images stay in place.</p>"
                "<p>Translating the only image, or adding another image, leaves margin "
                "on the shared canvas. On export, the outline’s bounding box becomes "
                "the frame, so the entered width and height describe that outline "
                "rather than the margin.</p>"
                "<p>Move is hidden while a layer is selected. A layer is not translated "
                "on its own. Duplicate it, or paint the additional geometry.</p>"
                + see_also(
                    [
                        ("several-images", "Multiple images"),
                        ("paint-tools", "Paint tools"),
                        ("board-size", "Board size"),
                    ]
                )
            ),
        ),
        Topic(
            id="projects",
            title="Projects and undo",
            section="Projects and export",
            summary="A project file stores the setup. The source images stay on disk.",
            body=(
                "<p><b>File &gt; New Project</b> (Ctrl+N) clears the project. "
                "<b>Save Project</b> (Ctrl+S) writes a .prj file. <b>Save Project As</b> "
                "(Ctrl+Shift+S) chooses a new path. <b>Open Project</b> (Ctrl+Shift+O) "
                "restores one.</p>"
                "<p>The file is JSON. It stores each layer’s name, type, side, color, "
                "mask parameters, visibility, invert state, negative sources, and painted "
                "mask pixels; each source’s side, visibility, background removal, "
                "flattening, and painted pixels; layer order; board size; output folder; "
                "and base name. Image paths are stored absolute and relative to the "
                "project file, so the folder can be moved. The image data is not embedded. "
                "If an image is missing, the program asks for its location.</p>"
                "<p>A one-image project is saved in the version-1 layout. A multi-image "
                "project is version 2. Version-1 files still open. A corrupt or "
                "unsupported file is rejected and does not replace the project that is open.</p>"
                "<p><b>Undo</b> (Ctrl+Z) and <b>Redo</b> (Ctrl+Shift+Z) cover layers, "
                "paint, images, flattening, background removal, board settings, visibility, "
                "and checker opacity. One stroke, line, rectangle, fill, or slider drag "
                "is one step. Zoom, pan, the current tool, and brush size are unchanged. "
                "Undoing back to the last save clears the unsaved marker in the title.</p>"
                "<p>With unsaved changes, closing the window, opening another project, "
                "or replacing an image asks whether to save, discard, or cancel.</p>"
                + see_also(
                    [
                        ("shortcuts", "Shortcuts"),
                        ("board-size", "Board size"),
                        ("adding-images", "Adding and replacing images"),
                    ]
                )
            ),
        ),
        Topic(
            id="board-size",
            title="Board size",
            section="Projects and export",
            summary="Width and height are the physical board in millimeters.",
            body=(
                "<p><b>File &gt; Board Settings</b> is available once an image is open. "
                "The same dimensions appear in the Gerber export dialog.</p>"
                + bullets(
                    [
                        "<b>Board width</b> and <b>Board height</b> are millimeters. 25.4 mm equals 1 inch. When no size has been set, the width starts at 50 mm.",
                        "<b>Lock aspect ratio to image</b> keeps the canvas proportions, including after background removal crops the image. Editing either dimension updates the other.",
                        "With the lock cleared, the image is mapped onto the entered rectangle and will stretch if the ratio differs from the canvas.",
                    ]
                )
                + "<p>With one image at the origin, the entered size is the size of that "
                "canvas. After another image is added, or an image is translated, export "
                "uses the outline’s bounding box as the frame. The entered width and "
                "height then describe that outline, and the artwork keeps its arrangement "
                "inside the frame. A locked aspect uses the same frame, so both axes "
                "share one scale.</p>"
                "<p>Output folder and base name entered here are stored with the project "
                "and restored in the export dialog. Board settings does not require a "
                "folder. Export does.</p>"
                + see_also(
                    [
                        ("export-gerber", "Gerber export"),
                        ("cut-outline", "Board outline"),
                        ("several-images", "Multiple images"),
                    ]
                )
            ),
        ),
        Topic(
            id="export-gerber",
            title="Gerber export",
            section="Projects and export",
            summary="Visible artwork is written as Gerber X2. Hidden layers are omitted.",
            body=(
                "<p>An image must be open. <b>File &gt; Export &gt; Gerber Files</b> "
                "(Ctrl+E) writes one file per populated group into a folder. "
                "<b>Gerber ZIP</b> (Ctrl+Shift+E) writes those files into "
                "<i>name</i>.zip and does not leave the loose files beside it. The name "
                "is the saved project file name, or the base name entered in the dialog.</p>"
                "<p>The dialog requires an output folder and a base name, and shows the "
                f"board size from {link('board-size', 'Board size')}. The base name cannot "
                "contain characters that are illegal in a file name.</p>"
                "<p>Visible layers that have artwork are unioned by type and side. A "
                "layer with the eye off is omitted. A layer with no color, no negative "
                "sources, and no painted pixels is omitted. File names use the base name:</p>"
                + bullets(
                    [
                        "Front copper: name-F_Cu.gtl",
                        "Back copper: name-B_Cu.gbl",
                        "Front mask openings: name-F_Mask.gts",
                        "Back mask openings: name-B_Mask.gbs",
                        "Front silkscreen: name-F_Silkscreen.gto",
                        "Back silkscreen: name-B_Silkscreen.gbo",
                        "Board outline: name-Edge_Cuts.gm1",
                    ]
                )
                + "<p>A file is written only for a group that produced geometry. A "
                "front-only design has no back files. Without a cut layer there is no "
                "Edge.Cuts file. Fabrication requires the outline.</p>"
                "<p>Back copper, openings, and silkscreen are mirrored left to right, "
                "matching the editor. The outline is not mirrored. Mask files are "
                "negative: the shapes are openings.</p>"
                "<p>Export stops if a visible cut has no outline, and names the layer. "
                "It also stops when no visible layer produced geometry.</p>"
                "<p>The files are artwork and a board profile. After a successful export, "
                "review them in the KiCad Gerber Viewer before fabrication.</p>"
                + see_also(
                    [
                        ("export-pictures", "Image export"),
                        ("before-you-order", "Fabrication review"),
                        ("expose-copper", "Solder mask openings"),
                        ("cut-outline", "Board outline"),
                    ]
                )
            ),
        ),
        Topic(
            id="export-pictures",
            title="Image export",
            section="Projects and export",
            summary="Writes a PNG per selected layer, and an optional rendered board.",
            body=(
                "<p><b>File &gt; Export &gt; Export Image</b> writes PNG files. It does "
                "not write Gerber files.</p>"
                "<p>Each checked layer is saved as its own PNG, named from the base name "
                "and the layer name. On pixels are the layer’s preview color, opaque. "
                "Off pixels are transparent. A cut is saved as its perimeter only. A "
                "layer with no color and no paint is disabled. Layers that are visible "
                "in the editor start checked.</p>"
                "<p><b>Export a fully rendered PCB image</b> writes a separate composite: "
                "dark green solder mask, lighter green where copper lies under the mask, "
                "bright gold where a solder mask opening exposes the copper, tan where "
                "an opening has no copper, and white silkscreen. Pixels outside the "
                "outline, including a cutout, are transparent.</p>"
                "<p>The composite includes every layer that has a mask, including layers "
                "left unchecked and layers hidden with the eye. A design with both a "
                "front and a back is written as <i>name</i>-PCB-Front.png and "
                "<i>name</i>-PCB-Back.png. A single-sided design is <i>name</i>-PCB.png. "
                "The back image keeps artwork where it was drawn and mirrors the outline, "
                "so the picture matches the board viewed from behind.</p>"
                + note(
                    "<p>Use the composite to confirm exposure. Bright gold means an "
                    "opening overlaps copper. Lighter green means copper remains under "
                    "the mask. Tan means the opening has no copper.</p>"
                )
                + see_also(
                    [
                        ("preview-colors", "Preview colors"),
                        ("expose-copper", "Solder mask openings"),
                        ("export-gerber", "Gerber export"),
                    ]
                )
            ),
        ),
        Topic(
            id="shortcuts",
            title="Shortcuts",
            section="Projects and export",
            summary="Keyboard and mouse shortcuts.",
            body=(
                bullets(
                    [
                        "<b>Ctrl+N</b> creates a project. <b>Ctrl+Shift+O</b> opens a project. <b>Ctrl+O</b> replaces the selected image.",
                        "<b>Ctrl+S</b> saves the project. <b>Ctrl+Shift+S</b> saves it under a new name.",
                        "<b>Ctrl+I</b> adds an image.",
                        "<b>Ctrl+E</b> exports Gerber files. <b>Ctrl+Shift+E</b> exports a Gerber zip.",
                        "<b>Ctrl+Z</b> undoes. <b>Ctrl+Shift+Z</b> redoes.",
                        "<b>F1</b> opens this window. <b>Help &gt; Tutorial</b> opens the tutorial.",
                        "<b>Ctrl+F</b> in this window focuses search. Esc clears the search when the field contains text.",
                        "The wheel zooms. Middle-drag pans while a paint tool is active.",
                        "<b>Ctrl</b> constrains a line to 45-degree increments and constrains a rectangle to a square.",
                        "<b>Esc</b> cancels an in-progress rectangle and cancels an in-progress image move.",
                    ]
                )
                + "<p>Search matches every word against the title, summary, and body. "
                "The best title match is selected. Other matches remain in the list.</p>"
                + see_also([("projects", "Projects and undo")])
            ),
        ),
        Topic(
            id="before-you-order",
            title="Fabrication review",
            section="Projects and export",
            summary="Checks to make before sending Gerber files for fabrication.",
            body=(
                "<p>Review the rendered image and the Gerber files together.</p>"
                + numbered(
                    [
                        "Export a rendered PCB image. Bright gold is exposed copper: a solder mask opening overlaps the copper. Lighter green is copper under the mask. Tan is an opening with no copper. White is silkscreen.",
                        "Confirm the outline, including cutouts. A cutout is a second cut layer whose perimeter lies inside another.",
                        "Check visibility. A hidden layer is omitted from the Gerber files and is still included in the rendered image.",
                        "Confirm the board size in millimeters and whether the aspect lock is enabled.",
                        "Export a Gerber ZIP and open it in the KiCad Gerber Viewer. Confirm copper, mask openings, silkscreen, and Edge.Cuts. KiCad identifies the files from their X2 attributes.",
                        "Specify mask color, legend color, and surface finish with the fabricator. The preview uses green mask, white legend, and a gold tone for exposed copper. Those choices are not stored in the Gerber files.",
                    ]
                )
                + note(
                    "<p>The files are artwork and a board profile. They do not place "
                    "components or check electrical connectivity. Send them for fabrication "
                    "after the viewer matches the intended board.</p>"
                )
                + see_also(
                    [
                        ("expose-copper", "Solder mask openings"),
                        ("export-gerber", "Gerber export"),
                        ("export-pictures", "Image export"),
                        ("cut-outline", "Board outline"),
                    ]
                )
            ),
        ),
    )


TOPICS: tuple[Topic, ...] = _build()
TOPICS_BY_ID: dict[str, Topic] = {topic.id: topic for topic in TOPICS}
