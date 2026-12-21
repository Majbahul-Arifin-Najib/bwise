"""Feature 3.7: the geometry and checks behind an AI design suggestion. No database or AI needed."""
import io

import ezdxf
import pytest

from app import design_geometry_ as g
from app.design_dxf_ import plan_dxf
from design_sample_ import BRIEF, design


def states(checks):
    return {c["title"]: c["state"] for c in checks}


def find(design_, floor, name):
    return next(room for room in design_["floors"][floor]["rooms"] if room["name"] == name)


def test_valid_layout_has_no_errors_and_meets_the_brief():
    layout = design()
    assert g.errors(layout, 30, 50) == []
    result = states(g.check(layout, BRIEF, 30, 50))
    assert "no" not in result.values()
    assert result["2 bedrooms per flat"] == result["1 car space"] == "ok"
    assert result["A parents' bedroom on the ground floor"] == "ok"


def test_overlap_is_an_error():
    layout = design()
    find(layout, 1, "Kitchen")["width"] = 11  # now runs into Bedroom 2
    problems = g.errors(layout, 30, 50)
    assert any("'Kitchen' and 'Bedroom 2' overlap" in p for p in problems)
    assert states(g.check(layout, BRIEF, 30, 50))["Rooms fill each floor exactly, without overlaps"] == "no"


def test_gap_is_an_error():
    layout = design()
    find(layout, 1, "Kitchen")["width"] = 9
    assert any("not covered by any room, around x 9-10" in p for p in g.errors(layout, 30, 50))


def test_rooms_cut_off_from_the_stair():
    layout = design()
    first = layout["floors"][1]
    # Bedroom 2's door to the passage; it still has a door to the balcony.
    first["openings"] = [o for o in first["openings"] if not (o["at"] == 35 and o["start"] == 15)]
    problems = g.errors(layout, 30, 50)
    assert "Floor 1: room 'Bedroom 2' cannot be reached from the stair through doors or openings." in problems
    assert "Floor 1: room 'Balcony' cannot be reached from the stair through doors or openings." in problems
    result = states(g.check(layout, BRIEF, 30, 50))
    assert result["Every room has a door or opening"] == "ok"
    assert result["Every room can be reached from the stair"] == "no"


def test_room_with_no_door_at_all():
    layout = design()
    ground = layout["floors"][0]
    ground["openings"] = [o for o in ground["openings"] if not (o["at"] == 35 and o["start"] == 15)]
    assert g.errors(layout, 30, 50) == [
        "Ground floor: room 'Store' cannot be reached from the stair through doors or openings."
    ]
    check = next(c for c in g.check(layout, BRIEF, 30, 50) if c["title"] == "Every room has a door or opening")
    assert check["state"] == "no" and "Store (Ground floor)" in check["detail"]


def test_bedroom_without_a_window():
    layout = design()
    first = layout["floors"][1]
    first["openings"] = [o for o in first["openings"] if not (o["kind"] == "window" and o["at"] == 50)]
    assert g.errors(layout, 30, 50) == []  # not a hard problem, so it is not sent back to Claude
    check = next(c for c in g.check(layout, BRIEF, 30, 50) if c["title"].startswith("Bedrooms, study"))
    assert check["state"] == "no" and "Bedroom 2 (Floor 1)" in check["detail"]


def test_floating_opening_and_moved_stair():
    layout = design()
    layout["floors"][1]["openings"].append({"kind": "door", "orientation": "vertical", "at": 5, "start": 1, "end": 4})
    find(layout, 1, "Stair")["y"] = 20.5
    problems = g.errors(layout, 30, 50)
    assert any("the door at x = 5 (y 1 to 4) is not on a wall" in p for p in problems)
    assert any("stair is not in the same place" in p for p in problems)


def test_brief_counts():
    layout = design()
    brief = BRIEF | {"bedrooms": 3, "carSpaces": 3, "study": True, "floors": 3}
    result = states(g.check(layout, brief, 30, 50))
    assert result["3 bedrooms per flat"] == "no"
    assert result["3 car spaces"] == "no"
    assert result["A study"] == "no"
    assert result["3 floors"] == "no"


def test_parents_bedroom_without_toilet_is_a_warning():
    layout = design()
    ground = layout["floors"][0]
    ground["openings"] = [o for o in ground["openings"] if not (o["at"] == 35 and o["start"] == 1)]
    check = next(c for c in g.check(layout, BRIEF, 30, 50) if c["title"].startswith("A parents'"))
    assert check["state"] == "warn" and "no toilet" in check["detail"]


def test_clear_size_and_feet_inches():
    assert g.feet_inches(13.9583) == "13'-11½\""
    assert g.feet_inches(12) == "12'-0\""
    assert g.feet_inches(7.0833, " 1/2") == "7'-1\""
    bedroom = find(design(), 1, "Bedroom 2")  # inner walls left, right and front; outer wall at the back
    clear = g.clear_size(bedroom, 30, 50)
    assert clear["width"] == pytest.approx(12.5 - 5 / 12, abs=0.001)
    assert clear["length"] == pytest.approx(15 - 2.5 / 12 - 10 / 12, abs=0.001)
    assert clear["text"] == "12'-1\" x 13'-11½\""


def test_minimum_size():
    layout = design()
    find(layout, 1, "Bath 1")["width"] = 4.5
    find(layout, 1, "Master bath")["x"] = 19.5
    find(layout, 1, "Master bath")["width"] = 10.5
    check = next(c for c in g.check(layout, BRIEF, 30, 50) if c["title"] == "Rooms meet the minimum clear sizes")
    assert check["state"] == "no" and "Bath 1 (Floor 1)" in check["detail"]


def test_union_area_and_outline():
    rects = [(0, 0, 10, 1), (0, 0, 1, 10), (9, 0, 10, 10)]
    assert g.union_area(rects) == pytest.approx(10 + 9 + 9)
    assert g.outline([(0, 0, 4, 4), (1, 1, 3, 3)]) == [[[0, 0], [4, 0], [4, 4], [0, 4]]]
    assert len(g.outline([(0, 0, 4, 1), (0, 3, 4, 4), (0, 0, 1, 4), (3, 0, 4, 4)])) == 2  # a ring has a hole


def test_walls_bricks_and_quantities():
    geometry = g.build(design(), BRIEF)
    ground = geometry["floors"][0]
    kinds = {piece["kind"] for piece in ground["walls"]}
    assert kinds == {"wall", "glass"}
    window = [p for p in ground["walls"] if p["kind"] == "glass" and p["x0"] == 0 and p["y0"] == 25]
    assert window and window[0]["z0"] == 3 and window[0]["z1"] == 7
    materials = {row["item"]: row["quantity"] for row in geometry["materials"]}
    assert materials["Bricks"] % 100 == 0 and 25000 < materials["Bricks"] < 40000
    assert materials["Sanitaryware set"] == 3
    assert materials["Door, 2'-6\" wide"] == 3
    assert geometry["totals"]["builtArea"] == 3000
    assert geometry["floors"][1]["plan"]["low"]  # the balcony parapets


def test_furniture_keeps_doors_clear():
    geometry = g.build(design(), BRIEF)
    for floor in geometry["floors"]:
        items = [f for f in floor["furniture"] if f["kind"] not in ("step", "landing")]
        for door in floor["plan"]["doors"]:
            hx, hy = door["hinge"]
            ox, oy = door["open"]
            swing = (min(hx, ox, door["closed"][0]), min(hy, oy, door["closed"][1]),
                     max(hx, ox, door["closed"][0]), max(hy, oy, door["closed"][1]))
            for item in items:
                overlap = g._overlap(swing, (item["x0"], item["y0"], item["x1"], item["y1"]))
                assert overlap == 0, (floor["name"], item["label"], door)
    labels = {f["label"] for f in geometry["floors"][1]["furniture"]}
    assert {"King bed", "Queen bed", "Sofa", "Dining table", "Counter", "WC", "Step", "Landing"} <= labels
    assert any(f["label"] == "Car" for f in geometry["floors"][0]["furniture"])


def test_stair_has_18_risers_reaching_the_next_floor():
    stair = [f for f in g.build(design(), BRIEF)["floors"][0]["furniture"] if f["kind"] in ("step", "landing")]
    tops = sorted(f["z1"] for f in stair)
    assert len(stair) == 17  # 16 steps and a landing; the 18th riser lands on the next floor
    assert tops[-1] == pytest.approx(10 - 10 / 18, abs=0.001)


def test_dxf_opens_cleanly():
    geometry = g.build(design(), BRIEF)
    data = plan_dxf(geometry, 1, "Test Tower", "PRJ-2026-001")
    doc = ezdxf.read(io.StringIO(data.decode()))
    assert doc.units == ezdxf.units.FT
    assert not doc.audit().errors
    layers = {entity.dxf.layer for entity in doc.modelspace()}
    assert {"A-WALL", "A-DOOR", "A-GLAZ", "A-FURN", "A-AREA", "A-DIMS"} <= layers
    texts = {e.dxf.text for e in doc.modelspace().query("TEXT")}
    assert {"CONCEPT BY AI", "NOT FOR CONSTRUCTION", "BEDROOM 2"} <= texts
