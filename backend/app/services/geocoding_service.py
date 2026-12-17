import httpx
from fastapi import HTTPException
from pydantic import ValidationError

from app.config import settings
from app.schemas.geocoding_schema import (
    GeocodingResponse,
    GeocodingResult,
)


async def search_addresses(text: str) -> GeocodingResponse:
    if not settings.geoapify_api_key.strip():
        raise HTTPException(
            status_code=503,
            detail="Address search is not configured.",
        )

    params = {
        "text": text,
        "filter": "countrycode:lv",
        "format": "json",
        "limit": 5,
        "apiKey": settings.geoapify_api_key,
    }

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(
                "https://api.geoapify.com/v1/geocode/search",
                params=params,
            )
    except httpx.TimeoutException:
        raise HTTPException(
            status_code=504,
            detail="Address search timed out. Please try again.",
        ) from None
    except httpx.RequestError:
        raise HTTPException(
            status_code=502,
            detail="Address search is temporarily unavailable.",
        ) from None

    if response.status_code == 429:
        raise HTTPException(
            status_code=503,
            detail="Address search limit reached. Please try later.",
        )

    if response.status_code != 200:
        raise HTTPException(
            status_code=502,
            detail="Address search provider returned an error.",
        )

    try:
        payload = response.json()
        items = payload["results"]

        if not isinstance(items, list):
            raise ValueError("Invalid results format")

        results = [
            GeocodingResult(
                label=item["formatted"],
                latitude=item["lat"],
                longitude=item["lon"],
            )
            for item in items
        ]
    except (ValueError, KeyError, TypeError, ValidationError):
        raise HTTPException(
            status_code=502,
            detail="Address search provider returned invalid data.",
        ) from None

    return GeocodingResponse(results=results)
