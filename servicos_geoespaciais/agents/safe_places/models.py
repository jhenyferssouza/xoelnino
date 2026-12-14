from datetime import datetime
from typing import Literal
from pydantic import BaseModel, Field, ConfigDict, model_validator

class TerritorialContext(BaseModel):
    # Consome o relatório completo do POST /territorial/v2/analyze.
    model_config = ConfigDict(extra="ignore")
    event_id: str = Field(min_length=3)
    station_id: str
    issued_at: datetime
    environment: Literal["simulation"]
    scenario: dict
    selection_type: Literal["demo_threshold_not_flood_extent"]
    selected_area_ids: list[int]
    absolute_water_elevation_m: None
    physical_water_arrival_time_minutes: None
    is_hydraulic_flood_extent: Literal[False]
    external_public_alert_permitted: Literal[False]
    @model_validator(mode="after")
    def check_context(self):
        if len(set(self.selected_area_ids)) != len(self.selected_area_ids):
            raise ValueError("IDs repetidos")
        if self.issued_at.utcoffset() is None:
            raise ValueError("Fuso horário obrigatório")
        return self

class Origin(BaseModel):
    model_config = ConfigDict(extra="forbid")
    longitude: float = Field(ge=-180, le=180)
    latitude: float = Field(ge=-90, le=90)

class UserProfile(BaseModel):
    model_config = ConfigDict(extra="forbid")
    party_size: int = Field(default=1, ge=1, le=100)
    mobility: Literal["unknown", "walking", "reduced", "wheelchair", "assisted"] = "unknown"
    needs_accessible_destination: bool | None = None
    pets_count: int | None = Field(default=None, ge=0, le=20)

class ContextRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    territorial_report: TerritorialContext
    origin: Origin | None = None
    profile: UserProfile = Field(default_factory=UserProfile)
