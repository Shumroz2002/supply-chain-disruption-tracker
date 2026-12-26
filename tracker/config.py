"""Places to watch and the limits that count as a disruption."""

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
