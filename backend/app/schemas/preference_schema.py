from typing import Literal

from pydantic import BaseModel, ConfigDict


class PreferencesResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    fuel_type: Literal["diesel", "diesel_plus", "petrol95", "petrol98", "lpg", "electric"] = "diesel"
    radius_km: Literal[5, 10, 20, 50, 100] = 5
