import requests # "requests" library import karo
                # Ye library internet pe request bhejne ka kaam karti hai

API_KEY = "cdd91b7aec035f91add25c5001fcaaae"
BASE_URL = "https://api.openweathermap.org/data/2.5"
GEO_URL = "https://api.openweathermap.org/geo/1.0"


def search_cities(query: str, limit: int = 5) -> list[dict]:
    """Return city suggestions for autocomplete."""
    if not query or len(query) < 2:
        return []
    try:
        r = requests.get(f"{GEO_URL}/direct", params={
            "q": query, "limit": limit, "appid": API_KEY
        }, timeout=5)
        r.raise_for_status()
        results = []
        
        for c in r.json():
            state = c.get("state", "")
            label = f"{c['name']}{', ' + state if state else ''}, {c['country']}"
            results.append({"label": label, "lat": c["lat"], "lon": c["lon"], "name": c["name"]})
        return results
    except Exception:
        return []


def get_weather_by_coords(lat: float, lon: float, units: str = "metric") -> dict:
    cur = requests.get(f"{BASE_URL}/weather", params={
        "lat": lat, "lon": lon, "appid": API_KEY, "units": units
    }, timeout=10)
    cur.raise_for_status()

    fc = requests.get(f"{BASE_URL}/forecast", params={
        "lat": lat, "lon": lon, "appid": API_KEY, "units": units
    }, timeout=10)
    fc.raise_for_status()

    return {"current": cur.json(), "forecast": fc.json()}


def get_weather_by_city(city: str, units: str = "metric") -> dict:
    cur = requests.get(f"{BASE_URL}/weather", params={
        "q": city, "appid": API_KEY, "units": units
    }, timeout=10)
    cur.raise_for_status()

    fc = requests.get(f"{BASE_URL}/forecast", params={
        "q": city, "appid": API_KEY, "units": units
    }, timeout=10)
    fc.raise_for_status()

    return {"current": cur.json(), "forecast": fc.json()}