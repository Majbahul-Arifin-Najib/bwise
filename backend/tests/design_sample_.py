"""A hand-made layout for the design tests: a 30 x 50 ft, 2-floor house that meets BRIEF exactly."""
import copy

BRIEF = {
    "width": 30,
    "depth": 50,
    "floors": 2,
    "flatsPerFloor": 1,
    "bedrooms": 2,
    "baths": 2,
    "carSpaces": 1,
    "roadSide": "south",
    "study": False,
    "prayer": False,
    "guest": False,
    "parentsBedroom": True,
    "servant": True,
    "notes": "",
}


def room(name, use, x, y, width, length):
    return {"name": name, "use": use, "x": x, "y": y, "width": width, "length": length}


def opening(kind, orientation, at, start, end):
    return {"kind": kind, "orientation": orientation, "at": at, "start": start, "end": end}


GROUND = {
    "name": "Ground floor",
    "rooms": [
        room("Parking", "parking", 0, 0, 22.5, 20),
        room("Lobby", "lobby", 22.5, 0, 7.5, 20),
        room("Stair", "stair", 22.5, 20, 7.5, 15),
        room("Parents' bedroom", "parents_bedroom", 0, 20, 13, 15),
        room("Passage", "passage", 13, 20, 9.5, 4),
        room("Servant", "servant", 13, 24, 9.5, 11),
        room("Bath", "bath", 0, 35, 6, 15),
        room("Store", "store", 6, 35, 24, 15),
    ],
    "openings": [
        opening("gate", "horizontal", 0, 1, 21),
        opening("door", "horizontal", 0, 24, 27.5),
        opening("door", "horizontal", 20, 24, 27),
        opening("door", "vertical", 22.5, 15, 18),
        opening("door", "vertical", 22.5, 20.5, 23.5),
        opening("door", "vertical", 13, 20.5, 23.5),
        opening("door", "horizontal", 24, 15, 18),
        opening("door", "horizontal", 35, 1, 3.5),
        opening("door", "horizontal", 35, 15, 18),
        opening("window", "vertical", 0, 25, 30),
        opening("vent", "vertical", 0, 44, 46),
    ],
}

FIRST = {
    "name": "Floor 1",
    "rooms": [
        room("Living", "living", 0, 0, 15, 20),
        room("Master bedroom", "master_bedroom", 15, 0, 15, 14),
        room("Bath 1", "bath", 15, 14, 7.5, 6),
        room("Master bath", "bath", 22.5, 14, 7.5, 6),
        room("Dining", "dining", 0, 20, 13, 15),
        room("Passage", "passage", 13, 20, 9.5, 15),
        room("Stair", "stair", 22.5, 20, 7.5, 15),
        room("Kitchen", "kitchen", 0, 35, 10, 15),
        room("Bedroom 2", "bedroom", 10, 35, 12.5, 15),
        room("Balcony", "balcony", 22.5, 35, 7.5, 15),
    ],
    "openings": [
        opening("door", "vertical", 22.5, 20.5, 24),
        opening("arch", "vertical", 13, 22, 30),
        opening("arch", "horizontal", 20, 2, 10),
        opening("door", "vertical", 15, 10, 13),
        opening("door", "horizontal", 20, 16, 18.5),
        opening("door", "horizontal", 14, 24, 26.5),
        opening("door", "horizontal", 35, 3, 6),
        opening("door", "horizontal", 35, 15, 18),
        opening("door", "vertical", 22.5, 40, 43),
        opening("window", "horizontal", 0, 3, 9),
        opening("window", "horizontal", 0, 19, 24),
        opening("window", "vertical", 0, 24, 29),
        opening("window", "vertical", 0, 40, 43.5),
        opening("window", "horizontal", 50, 13, 18),
        opening("vent", "vertical", 30, 16, 18),
        opening("parapet", "vertical", 30, 35, 50),
        opening("parapet", "horizontal", 50, 22.5, 30),
    ],
}


def design():
    """A fresh copy, so a test can change it freely."""
    return copy.deepcopy({
        "floors": [GROUND, FIRST],
        "why": ["Parking and the parents' bedroom are on the ground floor.", "The flat is on floor 1."],
    })
