import os

import httpx
from dotenv import load_dotenv

from tools.provider import ProviderError, get_json

load_dotenv()

GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"
PLACES_URL = "https://api.geoapify.com/v2/places"

API_TIMEOUT = 20.0
SEARCH_RADIUS = 5000

INTEREST_CATEGORIES = {
    "history": ["tourism.sights"],
    "culture": ["tourism.sights", "entertainment.museum"],
    "art": ["entertainment.museum", "entertainment.culture"],
    "nature": ["leisure.park", "natural"],
    "architecture": ["tourism.sights"],
    "food": ["catering.restaurant", "catering.cafe"],
    "shopping": ["commercial.shopping_mall"],
    "family": ["entertainment", "leisure.park"],
}


def geocode_city(city: str) -> dict:
    """Find city coordinates using Open-Meteo."""

    if not isinstance(city, str) or not city.strip():
        raise ValueError("City must not be empty.")

    if len(city) > 100:
        raise ValueError("City name is too long.")

    data = get_json(
        httpx.get,
        GEOCODING_URL,
        params={
            "name": city.strip(),
            "count": 1,
            "language": "en",
            "format": "json",
        },
        timeout=API_TIMEOUT,
        provider="Open-Meteo geocoding",
        component="geocoding",
    )

    results = data.get("results", [])

    if not isinstance(results, list):
        raise ProviderError("invalid_provider_response", "Open-Meteo returned invalid geocoding results.")
    if not results:
        raise ProviderError("city_not_found", "The geocoding service could not find the requested city.")

    location = results[0]
    if not isinstance(location, dict):
        raise ProviderError("invalid_provider_response", "Open-Meteo returned an invalid location.")

    name = location.get("name")
    country = location.get("country", "")
    latitude = location.get("latitude")
    longitude = location.get("longitude")
    if (
        not isinstance(name, str) or not name.strip() or not isinstance(country, str)
        or not valid_coordinates(latitude, longitude)
    ):
        raise ProviderError("invalid_provider_response", "Open-Meteo returned invalid location details.")
    return {
        "name": name,
        "country": country,
        "latitude": latitude,
        "longitude": longitude,
    }


def valid_coordinates(latitude, longitude) -> bool:
    return (
        type(latitude) in (int, float) and -90 <= latitude <= 90
        and type(longitude) in (int, float) and -180 <= longitude <= 180
    )


def get_categories(interests: list[str]) -> list[str]:
    """Convert user interests into supported API categories."""

    categories = set()

    for interest in interests:
        categories.update(
            INTEREST_CATEGORIES.get(
                interest.lower().strip(), []
            )
        )

    if not categories:
        categories.add("tourism.sights")

    return sorted(categories)


def search_places(
    city: str,
    interests: list[str],
    limit: int = 10,
) -> list[dict]:
    """Find real tourist places using Geoapify."""

    if not isinstance(city, str) or not city.strip():
        raise ValueError("City must not be empty.")

    if type(limit) is not int or not 1 <= limit <= 20:
        raise ValueError("Limit must be between 1 and 20.")

    if not isinstance(interests, list):
        raise ValueError("Interests must be a list.")

    if len(interests) > 10:
        raise ValueError("Too many interests.")

    if any(
        not isinstance(item, str) or len(item) > 100
        for item in interests
    ):
        raise ValueError("Invalid interest value.")

    api_key = os.getenv("GEOAPIFY_API_KEY", "").strip()

    if not api_key:
        raise ProviderError("provider_configuration", "Geoapify is not configured.")

    location = geocode_city(city)

    lat = location["latitude"]
    lon = location["longitude"]

    categories = get_categories(interests)

    print("[Places] Searching for places.")
    print(f"[Places] Categories: {', '.join(categories)}")

    data = get_json(
        httpx.get,
        PLACES_URL,
        params={
            "categories": ",".join(categories),
            "filter": f"circle:{lon},{lat},{SEARCH_RADIUS}",
            "bias": f"proximity:{lon},{lat}",
            "limit": min(limit * 3, 60),
            "apiKey": api_key,
        },
        timeout=API_TIMEOUT,
        provider="Geoapify",
        component="places",
    )

    features = data.get("features")

    if not isinstance(features, list):
        raise ProviderError("invalid_provider_response", "Geoapify returned invalid place records.")

    places = []
    seen_names = set()

    for feature in features:
        properties = feature.get("properties") if isinstance(feature, dict) else None
        if not isinstance(properties, dict):
            continue

        international = properties.get("name_international")
        name = international.get("en") if isinstance(international, dict) else None
        if not isinstance(name, str) or not name.strip():
            name = properties.get("name")
        if not isinstance(name, str):
            continue

        normalized_name = name.strip().casefold()

        if not normalized_name or normalized_name in seen_names:
            continue

        latitude = properties.get("lat")
        longitude = properties.get("lon")

        if not valid_coordinates(latitude, longitude):
            continue

        seen_names.add(normalized_name)

        place_categories = properties.get("categories", [])
        if not isinstance(place_categories, list):
            place_categories = []

        datasource = properties.get("datasource")
        datasource = datasource if isinstance(datasource, dict) else {}
        raw = datasource.get("raw", {})
        raw = raw if isinstance(raw, dict) else {}

        osm_types = {
            "n": "node",
            "w": "way",
            "r": "relation",
        }

        raw_osm_type = raw.get("osm_type")
        osm_type = osm_types.get(raw_osm_type) if isinstance(raw_osm_type, str) else None
        osm_id = raw.get("osm_id")

        url = None

        if osm_type and type(osm_id) in (int, str) and str(osm_id).isascii() and str(osm_id).isdigit():
            url = (
                f"https://www.openstreetmap.org/"
                f"{osm_type}/{osm_id}"
            )

        places.append({
            "name": name,
            "category": max(
                (category for category in place_categories if isinstance(category, str)),
                key=len,
                default="unknown",
            ),
            "address": properties.get("formatted", ""),
            "latitude": latitude,
            "longitude": longitude,
            "source": "Geoapify",
            "attribution": datasource.get(
                "attribution", ""
            ),
            "place_id": properties.get("place_id"),
            "url": url,
        })

        if len(places) >= limit:
            break

    print(f"[Places] Found {len(places)} places.")

    return places
