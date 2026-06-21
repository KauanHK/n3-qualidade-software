from pydantic import BaseModel


from datetime import date


class ServiceRevenue(BaseModel):
    service_name: str
    total_appointments: int
    revenue_brl: float


class RevenueReport(BaseModel):
    establishment_id: int
    start: date
    end: date
    total_revenue_brl: float
    by_service: list[ServiceRevenue]


class QueryParams(BaseModel):
    start: date
    end: date
