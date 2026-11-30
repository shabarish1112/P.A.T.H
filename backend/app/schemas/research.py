from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class ExperimentRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    benchmark_id: str = Field(default='path-research-benchmark-v1', pattern=r'^[A-Za-z0-9._-]{1,100}$')
    seeds: list[int] = Field(default_factory=lambda: [42, 77, 113], min_length=1, max_length=3)
    objective: Literal['balanced', 'high_recall', 'high_precision', 'capacity'] = 'balanced'
    review_capacity: int = Field(default=50, ge=1, le=500)

    @model_validator(mode='after')
    def unique_seeds(self) -> ExperimentRequest:
        if len(set(self.seeds)) != len(self.seeds) or any(
            seed < 0 or seed > 2147483647 for seed in self.seeds
        ):
            raise ValueError('Seeds must be unique nonnegative 32-bit integers')
        return self


class CapacityRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    candidate_id: str = Field(pattern=r'^[a-f0-9]{64}$')
    threshold: float = Field(ge=0, le=1)
    daily_capacity: int = Field(default=50, ge=1, le=500)
