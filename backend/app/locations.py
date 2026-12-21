"""Where things are, for the nearby sellers search (Member-3, feature 2.3).

Shops and project sites can have exact coordinates. When they do not, the centre of their area
is used instead, and the result is marked as approximate.
"""
import math
import re

# Approximate centres of common areas in and around Dhaka, as (latitude, longitude).
AREAS = {
    "Aftabnagar": (23.7680, 90.4450),
    "Agargaon": (23.7780, 90.3780),
    "Azimpur": (23.7290, 90.3850),
    "Badda": (23.7806, 90.4265),
    "Banani": (23.7937, 90.4066),
    "Banasree": (23.7630, 90.4400),
    "Baridhara": (23.7995, 90.4200),
    "Bashundhara R/A": (23.8180, 90.4330),
    "Cantonment": (23.8220, 90.3990),
    "Dhanmondi": (23.7465, 90.3760),
    "Farmgate": (23.7575, 90.3900),
    "Gazipur": (23.9999, 90.4203),
    "Gulshan": (23.7860, 90.4150),
    "Hazaribagh": (23.7350, 90.3620),
    "Jatrabari": (23.7105, 90.4345),
    "Kafrul": (23.7880, 90.3870),
    "Kawran Bazar": (23.7510, 90.3935),
    "Keraniganj": (23.6985, 90.3460),
    "Khilgaon": (23.7520, 90.4280),
    "Kuril": (23.8200, 90.4210),
    "Lalbagh": (23.7190, 90.3880),
    "Malibagh": (23.7490, 90.4125),
    "Merul Badda": (23.7740, 90.4250),
    "Moghbazar": (23.7490, 90.4035),
    "Mohakhali": (23.7780, 90.4005),
    "Mohammadpur": (23.7590, 90.3620),
    "Motijheel": (23.7330, 90.4175),
    "Mirpur": (23.8069, 90.3687),
    "Narayanganj": (23.6238, 90.5000),
    "Nikunja": (23.8320, 90.4180),
    "Pallabi": (23.8270, 90.3640),
    "Rampura": (23.7620, 90.4215),
    "Savar": (23.8583, 90.2667),
    "Shantinagar": (23.7400, 90.4140),
    "Shyamoli": (23.7740, 90.3650),
    "Tejgaon": (23.7640, 90.3930),
    "Tongi": (23.8915, 90.4023),
    "Uttara": (23.8759, 90.3795),
    "Wari": (23.7180, 90.4190),
}


def _words(text):
    return re.sub(r"[^a-z0-9]+", " ", (text or "").lower()).split()


def area_point(*texts):
    """The centre of the first known area named in any of the texts, such as 'Road 7, Dhanmondi R/A'."""
    for text in texts:
        words = _words(text)
        for name, point in AREAS.items():
            key = _words(name)[0]  # 'bashundhara' for 'Bashundhara R/A'
            if key in words:
                # 'Merul Badda' should not be taken for plain 'Badda'.
                longer = [n for n in AREAS if n != name and key in _words(n) and set(_words(n)) <= set(words)]
                if not longer:
                    return point
    return None


def place(latitude, longitude, *texts):
    """(latitude, longitude, approximate) from exact coordinates, else from the area named in texts."""
    if latitude is not None and longitude is not None:
        return latitude, longitude, False
    point = area_point(*texts)
    return (*point, True) if point else (None, None, True)


def distance_km(lat1, lng1, lat2, lng2):
    """Straight-line (haversine) distance between two points in kilometres."""
    radius = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lng2 - lng1)
    a = math.sin(d_phi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2) ** 2
    return radius * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))


# Coordinates must fall in or near Bangladesh.
LATITUDE_RANGE = (20.5, 26.7)
LONGITUDE_RANGE = (88.0, 92.7)
