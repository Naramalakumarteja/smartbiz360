"""Public response contracts for the analytical foundation."""
from pydantic import BaseModel


class DashboardResponse(BaseModel):
    revenue: float
    gross_profit: float
    net_profit: float
    profit_margin: float
    expenses: float
    orders: int
    customers: int
    health_score: float
    health_factors: dict[str, float]
    trend: list[dict]
    top_products: list[dict]
    underperforming: list[dict]
    top_customers: list[dict]
    channels: list[dict]


class ModuleResponse(BaseModel):
    scope: str
    rows: list[dict]


class ScenarioResponse(BaseModel):
    id: int
    baseline_profit: float
    projected_revenue: float
    projected_profit: float
    profit_change: float


class CopilotResponse(BaseModel):
    answer: str
    mode: str
    source: str
    external_ai: bool
