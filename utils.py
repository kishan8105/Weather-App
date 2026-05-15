from datetime import datetime


def get_gps_location() -> tuple[float, float, str]:
    """Detect location via IP geolocation."""
    import requests
    r = requests.get("https://ipinfo.io/json", timeout=6).json()
    lat, lon = map(float, r["loc"].split(","))
    city = r.get("city", "Your Location")
    return lat, lon, city


def format_time(unix_ts: int, fmt: str = "%I:%M %p") -> str:
    return datetime.fromtimestamp(unix_ts).strftime(fmt)


def format_day(unix_ts: int) -> str:
    return datetime.fromtimestamp(unix_ts).strftime("%a")


def format_full_date(unix_ts: int) -> str:
    return datetime.fromtimestamp(unix_ts).strftime("%A, %B %d")


def get_unit_symbol(units: str) -> str:
    return "°C" if units == "metric" else "°F"


def get_wind_unit(units: str) -> str:
    return "m/s" if units == "metric" else "mph"


def get_weather_gradient(condition: str) -> tuple[str, str]:
    """Return (top_color, bottom_color) based on weather condition."""
    c = condition.lower()
    if "clear" in c:
        return "#1a6fc4", "#0d3b6e"
    elif "cloud" in c:
        return "#4a6fa5", "#2d3f5f"
    elif "rain" in c or "drizzle" in c:
        return "#2c3e6b", "#1a2540"
    elif "thunder" in c or "storm" in c:
        return "#1a1a2e", "#0f0f1a"
    elif "snow" in c:
        return "#6b8cae", "#3d5a78"
    elif "mist" in c or "fog" in c or "haze" in c:
        return "#5a6e8a", "#3a4a5c"
    else:
        return "#1e3a5f", "#0d1f35"


def uv_level(uvi: float) -> str:
    if uvi < 3:
        return "Low"
    elif uvi < 6:
        return "Moderate"
    elif uvi < 8:
        return "High"
    elif uvi < 11:
        return "Very High"
    return "Extreme"