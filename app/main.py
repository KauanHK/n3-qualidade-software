import sqlite3
from contextlib import asynccontextmanager
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Annotated

import aiosqlite
from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel

DB_PATH = Path("appointments.db")


def seed_database() -> None:
    """Popula um SQLite com ~200k agendamentos fake (histórico de 5 estabelecimentos)."""

    if DB_PATH.exists():
        return

    conn = sqlite3.connect(DB_PATH)
    conn.execute(
        """
        CREATE TABLE appointments (
            id               INTEGER PRIMARY KEY,
            establishment_id INTEGER NOT NULL,
            service_name     TEXT    NOT NULL,
            price_cents      INTEGER NOT NULL,
            status           TEXT    NOT NULL,
            scheduled_at     TEXT    NOT NULL
        )
        """
    )

    services = [
        ("Corte Feminino", 8000),
        ("Corte Masculino", 5000),
        ("Coloração", 18000),
        ("Manicure", 4000),
        ("Limpeza de Pele", 12000),
    ]
    base = datetime(2025, 1, 1)
    rows = []
    for i in range(200_000):
        service_name, price_cents = services[i % len(services)]
        rows.append(
            (
                i,
                (i % 5) + 1,  # establishment_id 1..5
                service_name,
                price_cents,
                "completed" if i % 7 else "cancelled",  # ~14% cancelados
                (base + timedelta(minutes=i * 3)).isoformat(),
            )
        )

    conn.executemany("INSERT INTO appointments VALUES (?, ?, ?, ?, ?, ?)", rows)
    conn.execute(
        "CREATE INDEX idx_estab_date ON appointments(establishment_id, scheduled_at)"
    )
    conn.commit()
    conn.close()


@asynccontextmanager
async def lifespan(app: FastAPI):
    seed_database()
    yield


app = FastAPI(title="Salon Analytics API", lifespan=lifespan)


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


@app.get("/establishments/{establishment_id}/reports/revenue")
async def revenue_report(
    establishment_id: int,
    query_params: Annotated[QueryParams, Depends()],
) -> RevenueReport:

    if query_params.end < query_params.start:
        raise HTTPException(status_code=422, detail="end deve ser >= start")

    async with aiosqlite.connect(DB_PATH) as conn:  # conexão não bloqueia o event loop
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
            rows = await cursor.fetchall()  # await libera o loop durante o fetch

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
