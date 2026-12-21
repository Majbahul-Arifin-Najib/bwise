"""The floor plan of an AI design suggestion as a DXF file for AutoCAD (feature 3.7).

Drawn in feet from BuildWise's own geometry, on the usual architectural layers.
"""
import io
import math
from datetime import date

import ezdxf
from ezdxf import units
from ezdxf.enums import TextEntityAlignment

from .design_geometry_ import feet_inches

# Layer: AutoCAD colour number.
LAYERS = {
    "A-WALL": 8,  # grey
    "A-DOOR": 2,  # yellow
    "A-GLAZ": 5,  # blue
    "A-FURN": 6,  # magenta
    "A-AREA": 3,  # green
    "A-DIMS": 4,  # cyan
    "A-ANNO": 7,  # white or black
}
HALF = " 1/2"  # not every AutoCAD font has the ½ sign


def _text(msp, text, at, height, layer, rotation=0, align=TextEntityAlignment.MIDDLE_CENTER, color=None):
    text = " ".join(str(text).split())  # a DXF text is one line
    attribs = {"layer": layer, "height": height, "rotation": rotation, "style": "BW"}
    if color:
        attribs["color"] = color
    msp.add_text(text, dxfattribs=attribs).set_placement(at, align=align)


def _rect(msp, x0, y0, x1, y1, layer):
    msp.add_lwpolyline([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], close=True, dxfattribs={"layer": layer})


def _angle(point, centre):
    return math.degrees(math.atan2(point[1] - centre[1], point[0] - centre[0])) % 360


def plan_dxf(geometry, floor_index, project_name, project_code):
    """The DXF file as bytes."""
    floor = geometry["floors"][floor_index]
    width, depth = geometry["width"], geometry["depth"]
    doc = ezdxf.new("R2010", setup=True)
    doc.units = units.FT
    doc.header["$MEASUREMENT"] = 0  # imperial
    doc.styles.new("BW", dxfattribs={"font": "arial.ttf"})
    for name, colour in LAYERS.items():
        doc.layers.add(name, color=colour)
    doc.dimstyles.new("BW", dxfattribs={
        "dimtxt": 0.45, "dimasz": 0.3, "dimexe": 0.25, "dimexo": 0.2, "dimgap": 0.1, "dimtad": 1, "dimtsz": 0.2,
        "dimclrd": 4, "dimclre": 4, "dimclrt": 4, "dimtxsty": "BW",
    })
    msp = doc.modelspace()
    plan = floor["plan"]

    hatch = msp.add_hatch(color=8, dxfattribs={"layer": "A-WALL"})
    for loop in plan["walls"]:
        msp.add_lwpolyline(loop, close=True, dxfattribs={"layer": "A-WALL"})
        hatch.paths.add_polyline_path(loop, is_closed=True)
    for x0, y0, x1, y1 in plan["low"]:
        _rect(msp, x0, y0, x1, y1, "A-WALL")

    for door in plan["doors"]:
        hinge, closed, open_ = door["hinge"], door["closed"], door["open"]
        msp.add_line(hinge, open_, dxfattribs={"layer": "A-DOOR"})
        start, end = _angle(closed, hinge), _angle(open_, hinge)
        turn = (closed[0] - hinge[0]) * (open_[1] - hinge[1]) - (closed[1] - hinge[1]) * (open_[0] - hinge[0])
        if turn < 0:
            start, end = end, start
        msp.add_arc(hinge, door["width"], start, end, dxfattribs={"layer": "A-DOOR"})
    for x0, y0, x1, y1 in plan["dashed"]:
        msp.add_line((x0, y0), (x1, y1), dxfattribs={"layer": "A-DOOR", "linetype": "DASHED", "ltscale": 0.1})
    for x0, y0, x1, y1 in plan["glazing"]:
        msp.add_line((x0, y0), (x1, y1), dxfattribs={"layer": "A-GLAZ"})
    for item in floor["furniture"]:
        _rect(msp, item["x0"], item["y0"], item["x1"], item["y1"], "A-FURN")

    for room in floor["rooms"]:
        clear = room["clear"]
        cx, cy = (clear["x0"] + clear["x1"]) / 2, (clear["y0"] + clear["y1"]) / 2
        sideways = clear["width"] < 5
        size = f"{feet_inches(clear['width'], HALF)} x {feet_inches(clear['length'], HALF)}"
        lines = [(room["name"].upper(), 0.5, None), (size, 0.38, 4), (f"{clear['area']:g} SQFT", 0.38, 3)]
        for k, (text, height, colour) in enumerate(lines):
            offset = (1 - k) * 0.75
            at = (cx - offset, cy) if sideways else (cx, cy + offset)
            _text(msp, text, at, height, "A-AREA", rotation=90 if sideways else 0, color=colour)

    front, left = floor["dims"]["front"], floor["dims"]["left"]
    for a, b in zip(front, front[1:]):
        msp.add_linear_dim(base=(a, -3), p1=(a, 0), p2=(b, 0), text=feet_inches(b - a, HALF), dimstyle="BW",
                           dxfattribs={"layer": "A-DIMS"}).render()
    msp.add_linear_dim(base=(0, -5.5), p1=(0, 0), p2=(width, 0), text=feet_inches(width, HALF), dimstyle="BW",
                       dxfattribs={"layer": "A-DIMS"}).render()
    for a, b in zip(left, left[1:]):
        msp.add_linear_dim(base=(-3, a), p1=(0, a), p2=(0, b), angle=90, text=feet_inches(b - a, HALF), dimstyle="BW",
                           dxfattribs={"layer": "A-DIMS"}).render()
    msp.add_linear_dim(base=(-5.5, 0), p1=(0, 0), p2=(0, depth), angle=90, text=feet_inches(depth, HALF), dimstyle="BW",
                       dxfattribs={"layer": "A-DIMS"}).render()

    # Title block under the plan.
    top, bottom = -8.0, -14.5
    _rect(msp, -6, bottom, width, top, "A-ANNO")
    msp.add_line((width * 0.6, bottom), (width * 0.6, top), dxfattribs={"layer": "A-ANNO"})  # the warning goes right of this
    _text(msp, "BuildWise", (-5.3, top - 1.1), 0.9, "A-ANNO", align=TextEntityAlignment.LEFT)
    _text(msp, f"{project_name} ({project_code})", (-5.3, top - 2.5), 0.5, "A-ANNO", align=TextEntityAlignment.LEFT)
    _text(msp, f"{floor['name']} plan - {feet_inches(width, HALF)} x {feet_inches(depth, HALF)}", (-5.3, top - 3.5), 0.45,
          "A-ANNO", align=TextEntityAlignment.LEFT)
    _text(msp, f"Units: feet. Road side: {geometry.get('roadSide', 'south')}. {date.today():%d %b %Y}", (-5.3, top - 4.5),
          0.4, "A-ANNO", align=TextEntityAlignment.LEFT)
    # Sized to fit the right-hand box, however narrow the building is.
    warning = min(0.55, width * 0.4 / (20 * 0.75))
    middle = (top + bottom) / 2
    _text(msp, "CONCEPT BY AI", (width * 0.8, middle + warning * 0.9), warning, "A-ANNO", color=1)
    _text(msp, "NOT FOR CONSTRUCTION", (width * 0.8, middle - warning * 0.9), warning, "A-ANNO", color=1)

    stream = io.StringIO()
    doc.write(stream)
    return stream.getvalue().encode("utf-8")
