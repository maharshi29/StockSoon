from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from stocksoon.models.estimators import NAMES


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class Training(Input):
    dataset_id: str
    models: list[str] | None = None
    trials: int | None = Field(None, ge=0, le=50)
    folds: int | None = Field(None, ge=1, le=12)
    coverage: float | None = Field(None, gt=0.5, lt=1)

    @model_validator(mode="after")
    def valid(self):
        if self.models is not None and not set(self.models) <= set(NAMES):
            raise ValueError("Unknown model")
        return self


class Forecast(Input):
    dataset: str
    model_id: str | None = None
    name: str | None = None
    horizon: Literal[7, 14, 28] = 28
    product_id: str | None = None
    store_id: str | None = None
    price: float | None = Field(None, ge=0, le=1e7)
    promotion: bool | None = None


class Policy(Input):
    lead_time: int | None = Field(None, ge=1, le=27)
    review_period: int | None = Field(None, ge=1, le=27)
    current_stock: int | None = Field(None, ge=0)
    on_order: int | None = Field(None, ge=0)
    backorders: int | None = Field(None, ge=0)
    service_level: float | None = Field(None, ge=0.5, lt=1)
    holding_cost: float | None = Field(None, ge=0)
    penalty: float | None = Field(None, ge=0)


class Order(Policy):
    run_id: str


class Job(BaseModel):
    job_id: str


class Identity(BaseModel):
    dataset_id: str


class Result(BaseModel):
    run_id: str
    values: list[dict]
