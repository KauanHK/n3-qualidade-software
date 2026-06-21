import sqlite3
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException

from app.schemas import RevenueReport
from app.seed import seed_database, DB_PATH
from app.schemas import QueryParams, ServiceRevenue


@asynccontextmanager
async def lifespan(app: FastAPI):
    seed_database()
    yield


app = FastAPI(title="Salon Analytics API", lifespan=lifespan)


@app.get("/establishments/{establishment_id}/reports/revenue")
async def revenue_report(
    establishment_id: int,
    query_params: Annotated[QueryParams, Depends()],
) -> RevenueReport:

    if query_params.end < query_params.start:
        raise HTTPException(status_code=422, detail="end deve ser >= start")

    conn = sqlite3.connect(DB_PATH)  # abre conexão bloqueante no event loop
    try:
        cursor = conn.execute(
            """
            SELECT service_name,
                   COUNT(*)         AS qty,
                   SUM(price_cents) AS total_cents
            FROM appointments
            WHERE establishment_id = ?
              AND status = 'completed'
              AND scheduled_at BETWEEN ? AND ?
            GROUP BY service_name
            ORDER BY total_cents DESC
            """,
            (
                establishment_id,
                query_params.start.isoformat(),
                f"{query_params.end.isoformat()}T23:59:59",
            ),
        )
        rows = cursor.fetchall()  # fetch ainda bloqueando o loop
    finally:
        conn.close()

    by_service = [
        ServiceRevenue(
            service_name=name,
            total_appointments=qty,
            revenue_brl=total_cents / 100,
        )
        for name, qty, total_cents in rows
    ]

    return RevenueReport(
        establishment_id=establishment_id,
        start=query_params.start,
        end=query_params.end,
        total_revenue_brl=sum(s.revenue_brl for s in by_service),
        by_service=by_service,
    )
