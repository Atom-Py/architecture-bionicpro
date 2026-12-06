from datetime import date, datetime

from msgspec import Struct


class ReportDay(Struct):
    report_date: date
    prosthesis_id: int
    model: str
    serial_number: str
    full_name: str
    movements: int
    avg_reaction_ms: float
    max_reaction_ms: int
    errors: int
    avg_battery_pct: float


class Report(Struct):
    username: str
    date_from: date
    date_to: date
    processed_until: date | None
    days: list[ReportDay]


class ReportLink(Struct):
    url: str
    expires_at: datetime
