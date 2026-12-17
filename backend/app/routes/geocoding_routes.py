from fastapi import APIRouter, HTTPException, Query

from app.schemas.geocoding_schema import GeocodingResponse
from app.services.geocoding_service import search_addresses


router = APIRouter(
    prefix="/api/geocoding",
    tags=["geocoding"],
)


@router.get("/search", response_model=GeocodingResponse)
async def search_geocoding(
    text: str = Query(min_length=3, max_length=200),
) -> GeocodingResponse:
    query = text.strip()

    if len(query) < 3:
        raise HTTPException(
            status_code=422,
            detail="Enter at least 3 characters.",
        )

    return await search_addresses(query)