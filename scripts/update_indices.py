#!/usr/bin/env python3
"""Fetch and validate monthly BCB SGS indices for AtualizaRO."""

from __future__ import annotations

import json
import sys
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
INDEX_FILE = ROOT / "indices.json"
STATUS_FILE = ROOT / "indices-status.json"
SERIES = {"ipca": 433, "selic": 4390, "legal": 29543}
START_MONTH = "1986-01"
API_ROOT = "https://api.bcb.gov.br/dados/serie/bcdata.sgs"


class IndexUpdateError(Exception):
    """Raised when an official index series cannot be trusted."""


def month_range(first: str, last: str) -> list[str]:
    year, month = map(int, first.split("-"))
    end_year, end_month = map(int, last.split("-"))
    result = []
    while (year, month) <= (end_year, end_month):
        result.append(f"{year:04d}-{month:02d}")
        month += 1
        if month == 13:
            year += 1
            month = 1
    return result


def parse_decimal(value: object, series_id: int) -> Decimal:
    text = str(value).strip().replace(",", ".")
    try:
        result = Decimal(text)
    except InvalidOperation as exc:
        raise IndexUpdateError(f"Série SGS {series_id} retornou valor inválido.") from exc
    if not result.is_finite():
        raise IndexUpdateError(f"Série SGS {series_id} retornou valor não finito.")
    return result


def fetch_series(series_id: int, start: date, end: date) -> dict[str, Decimal]:
    monthly: dict[str, Decimal] = {}
    chunk_start = start
    while chunk_start <= end:
        chunk_end = min(date(chunk_start.year + 4, 12, 31), end)
        query = urlencode(
            {
                "formato": "json",
                "dataInicial": chunk_start.strftime("%d/%m/%Y"),
                "dataFinal": chunk_end.strftime("%d/%m/%Y"),
            }
        )
        url = f"{API_ROOT}.{series_id}/dados?{query}"
        request = Request(url, headers={"Accept": "application/json", "User-Agent": "AtualizaRO-index-sync/1.0"})
        try:
            with urlopen(request, timeout=45) as response:
                raw = json.load(response)
        except HTTPError as exc:
            raise IndexUpdateError(f"Consulta da série SGS {series_id} falhou (HTTP {exc.code}).") from exc
        except (URLError, TimeoutError, OSError, json.JSONDecodeError) as exc:
            raise IndexUpdateError(f"Não foi possível consultar a série SGS {series_id}.") from exc

        if not isinstance(raw, list) or not raw:
            chunk_start = chunk_end + timedelta(days=1)
            continue

        for item in raw:
            try:
                observation_date = datetime.strptime(item["data"], "%d/%m/%Y").date()
                month = observation_date.strftime("%Y-%m")
                value = parse_decimal(item["valor"], series_id)
            except (KeyError, TypeError, ValueError) as exc:
                raise IndexUpdateError(f"Formato inesperado na série SGS {series_id}.") from exc
            if month in monthly:
                raise IndexUpdateError(f"A série SGS {series_id} retornou mais de um valor em {month}.")
            monthly[month] = value

        chunk_start = chunk_end + timedelta(days=1)
    if not monthly:
        raise IndexUpdateError(f"A série SGS {series_id} não retornou dados.")
    return monthly


def merge_monthly(
    ipca: dict[str, Decimal],
    selic: dict[str, Decimal],
    legal: dict[str, Decimal],
) -> list[dict[str, object]]:
    if not ipca:
        raise IndexUpdateError("A série IPCA SGS 433 veio vazia.")
    if not selic:
        raise IndexUpdateError("A série Selic SGS 4390 veio vazia.")
    if not legal:
        raise IndexUpdateError("A série Taxa Legal SGS 29543 veio vazia.")

    legal_start = "2024-08"
    first = max(START_MONTH, min(ipca), min(selic))
    latest = min(max(ipca), max(selic), max(legal))
    months = month_range(first, latest)
    rows = []
    for month in months:
        if month not in ipca or month not in selic:
            raise IndexUpdateError(f"Falta IPCA ou Selic mensal em {month}.")
        legal_rate = legal.get(month)
        if month >= legal_start and legal_rate is None:
            raise IndexUpdateError(f"Falta Taxa Legal SGS 29543 em {month}.")
        rows.append(
            {
                "month": month,
                "ipca": float(ipca[month]),
                "selic": float(selic[month]),
                "legal": float(legal_rate) if legal_rate is not None else None,
            }
        )
    if not rows or rows[-1]["month"] != latest:
        raise IndexUpdateError("As séries não têm uma competência final comum.")
    return rows


def previous_complete_month(today: date) -> date:
    return date(today.year, today.month, 1) - timedelta(days=1)


def write_json(path: Path, payload: dict[str, object]) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def existing_payload() -> dict[str, object]:
    try:
        payload = json.loads(INDEX_FILE.read_text(encoding="utf-8"))
        return payload if isinstance(payload, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def main() -> int:
    checked_at = datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
    today = datetime.now(timezone.utc).date()
    end = previous_complete_month(today)
    old = existing_payload()
    try:
        start = date.fromisoformat(f"{START_MONTH}-01")
        ipca = fetch_series(SERIES["ipca"], start, end)
        selic = fetch_series(SERIES["selic"], start, end)
        legal = fetch_series(SERIES["legal"], date(2024, 8, 1), end)
        rows = merge_monthly(ipca, selic, legal)
        if not rows:
            raise IndexUpdateError("Nenhuma competência completa foi encontrada.")

        data_changed = (
            old.get("indices") != rows
            or old.get("source_series") != SERIES
            or old.get("latest_month") != rows[-1]["month"]
        )
        payload = {
            "source": "Banco Central do Brasil — SGS",
            "source_series": SERIES,
            "latest_month": rows[-1]["month"],
            "updated_at": checked_at if data_changed else old.get("updated_at", checked_at),
            "indices": rows,
        }
        write_json(INDEX_FILE, payload)
        write_json(
            STATUS_FILE,
            {
                "ok": True,
                "checked_at": checked_at,
                "latest_month": rows[-1]["month"],
                "series": SERIES,
                "message": "As três séries oficiais foram consultadas e validadas.",
            },
        )
        print(f"Índices SGS 433, 4390 e 29543 validados até {rows[-1]['month']}.")
        return 0
    except IndexUpdateError as exc:
        message = f"Atualização oficial falhou: {exc} Cálculos bloqueados até nova validação."
        write_json(
            STATUS_FILE,
            {
                "ok": False,
                "checked_at": checked_at,
                "latest_month": old.get("latest_month"),
                "series": SERIES,
                "message": message,
            },
        )
        print(message, file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
