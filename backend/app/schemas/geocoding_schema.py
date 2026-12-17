from pydantic import BaseModel, Field


class GeocodingResult(BaseModel):
    label: str
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)


class GeocodingResponse(BaseModel):
    results: list[GeocodingResult]