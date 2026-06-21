from contextlib import asynccontextmanager
from typing import Annotated
import asyncio
import os

import aiosqlite
from fastapi import Depends, FastAPI, HTTPException
from app.schemas import QueryParams, RevenueReport, ServiceRevenue

from app.seed import seed_database, DB_PATH

MAX_DB_CONNECTIONS = (os.cpu_count() or 4) * 2
_db_semaphore: asyncio.Semaphore


@asynccontextmanager
async def lifespan(app: FastAPI):
    global _db_semaphore
    seed_database()
    async with aiosqlite.connect(DB_PATH) as conn:
        await conn.execute("PRAGMA journal_mode=WAL")
        await conn.commit()
    _db_semaphore = asyncio.Semaphore(MAX_DB_CONNECTIONS)
    yield


app = FastAPI(title="Salon Analytics API", lifespan=lifespan)


@app.get("/establishments/{establishment_id}/reports/revenue")
async def revenue_report(
    establishment_id: int,
    query_params: Annotated[QueryParams, Depends()],
) -> RevenueReport:

    if query_params.end < query_params.start:
        raise HTTPException(status_code=422, detail="end deve ser >= start")

    async with _db_semaphore:
        async with aiosqlite.connect(DB_PATH) as conn:
            async with conn.execute(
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
            ) as cursor:
                rows = await cursor.fetchall()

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
