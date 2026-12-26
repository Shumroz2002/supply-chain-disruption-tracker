"""Places and routes to watch, and the limits that count as a disruption."""

# Freight hubs: name -> (latitude, longitude)
HUBS = {
    "Vancouver": (49.28, -123.12),
    "Calgary": (51.05, -114.07),
    "Edmonton": (53.55, -113.49),
    "Regina": (50.45, -104.61),
    "Winnipeg": (49.90, -97.14),
    "Thunder Bay": (48.38, -89.25),
    "Brampton": (43.68, -79.76),
    "Windsor": (42.31, -83.04),
    "Montreal": (45.50, -73.57),
    "Halifax": (44.65, -63.58),
}

# API field -> (label, unit, medium limit, high limit). These are chosen starting points.
WEATHER_LIMITS = {
    "snowfall_sum": ("Snow", "cm", 5, 15),
    "precipitation_sum": ("Precipitation", "mm", 25, 50),
    "wind_gusts_10m_max": ("Wind gusts", "km/h", 70, 90),
}

# British Columbia highways as (highway, DriveBC district). The district matters: Vancouver
# Island has its own piece of Highway 1 that no truck to Calgary ever uses.
VANCOUVER_TO_CALGARY = [
    ("Highway 1", "Lower Mainland District"),
    ("Highway 1", "Thompson-Nicola District"),
    ("Highway 1", "Okanagan-Shuswap District"),
    ("Highway 1", "Rocky Mountain District"),
    ("Highway 5", "Lower Mainland District"),
    ("Highway 5", "Thompson-Nicola District"),
]
VANCOUVER_TO_EDMONTON = [
    ("Highway 1", "Lower Mainland District"),
    ("Highway 5", "Lower Mainland District"),
    ("Highway 5", "Thompson-Nicola District"),
    ("Highway 5", "Fort George District"),
    ("Highway 16", "Fort George District"),
]

# Example freight routes, chosen for this project. They are not any company's real network.
# (stops in driving order, BC highways used, directions of travel on those highways)
ROUTES = [
    (["Vancouver", "Calgary"], VANCOUVER_TO_CALGARY, ["E", "N"]),
    (["Calgary", "Vancouver"], VANCOUVER_TO_CALGARY, ["W", "S"]),
    (["Vancouver", "Edmonton"], VANCOUVER_TO_EDMONTON, ["E", "N"]),
    (["Edmonton", "Vancouver"], VANCOUVER_TO_EDMONTON, ["W", "S"]),
    (["Calgary", "Regina", "Winnipeg"], [], []),
    (["Winnipeg", "Thunder Bay", "Brampton"], [], []),
    (["Windsor", "Brampton"], [], []),
    (["Brampton", "Montreal"], [], []),
    (["Montreal", "Halifax"], [], []),
]
