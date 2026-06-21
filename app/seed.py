from pathlib import Path
import sqlite3
from datetime import datetime, timedelta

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
