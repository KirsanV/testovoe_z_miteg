"""Агрегация заказов интернет-магазина: sales.csv -> daily_by_sku.csv."""

from __future__ import annotations

import csv
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Iterator

INPUT_PATH = Path("sales.csv")
OUTPUT_PATH = Path("daily_by_sku.csv")
OUTPUT_FIELDS = ("sku", "order_date", "orders", "revenue")

DELIVERED = "delivered"
CANCELLED = "cancelled"

STATUS_ALIASES = {
    "delivered": DELIVERED,
    "cancelled": CANCELLED,
    "canceled": CANCELLED,
}


@dataclass(frozen=True, slots=True)
class Order:
    """Один уникальный заказ после очистки входной строки."""

    order_id: str
    sku: str
    order_date: str
    quantity: int
    price: float
    status: str

    @property
    def line_revenue(self) -> float:
        """Выручка по строке заказа: quantity * price."""
        return self.quantity * self.price


@dataclass(frozen=True, slots=True)
class DailySkuStats:
    """Агрегат по паре артикул + день."""

    sku: str
    order_date: str
    orders: int
    revenue: float


@dataclass(slots=True)
class _Bucket:
    """Временный аккумулятор при агрегации."""

    orders: int = 0
    revenue: float = 0.0


def parse_int(value: str, *, default: int = 0) -> int:
    """Парсит целое; пустая строка даёт default."""
    text = value.strip()
    if not text:
        return default
    return int(text)


def parse_float(value: str, *, default: float = 0.0) -> float:
    """Парсит float; пустая строка даёт default."""
    text = value.strip()
    if not text:
        return default
    return float(text)


def normalize_status(raw: str) -> str | None:
    """Приводит статус к каноническому виду или возвращает None."""
    return STATUS_ALIASES.get(raw.strip().lower())


def parse_order(row: dict[str, str]) -> Order | None:
    """Собирает Order из CSV-строки; при битых полях возвращает None."""
    order_id = row.get("order_id", "").strip()
    sku = row.get("sku", "").strip()
    order_date = row.get("order_date", "").strip()
    status = normalize_status(row.get("status", ""))

    if not order_id or not sku or not order_date or status is None:
        return None

    try:
        quantity = parse_int(row.get("quantity", ""))
        price = parse_float(row.get("price", ""))
    except ValueError:
        return None

    return Order(
        order_id=order_id,
        sku=sku,
        order_date=order_date,
        quantity=quantity,
        price=price,
        status=status,
    )


def iter_unique_orders(rows: Iterable[dict[str, str]]) -> Iterator[Order]:
    """Отдаёт заказы без повторов order_id (оставляет первое валидное вхождение)."""
    seen: set[str] = set()

    for row in rows:
        order = parse_order(row)
        if order is None or order.order_id in seen:
            continue
        seen.add(order.order_id)
        yield order


def load_orders(path: Path) -> list[Order]:
    """Читает CSV и возвращает список уникальных заказов."""
    with path.open(encoding="utf-8", newline="") as file:
        return list(iter_unique_orders(csv.DictReader(file)))


def aggregate_daily_by_sku(orders: Iterable[Order]) -> list[DailySkuStats]:
    """Считает orders и revenue по sku и дате, сортирует результат."""
    buckets: dict[tuple[str, str], _Bucket] = defaultdict(_Bucket)

    for order in orders:
        bucket = buckets[(order.sku, order.order_date)]
        bucket.orders += 1
        if order.status == DELIVERED:
            bucket.revenue += order.line_revenue

    result = [
        DailySkuStats(
            sku=sku,
            order_date=order_date,
            orders=bucket.orders,
            revenue=bucket.revenue,
        )
        for (sku, order_date), bucket in buckets.items()
    ]
    result.sort(key=lambda item: (item.sku, item.order_date))
    return result


def format_revenue(value: float) -> int | float:
    """Пишет целое без .0, если дробной части нет."""
    return int(value) if value == int(value) else value


def write_daily_by_sku(path: Path, rows: Iterable[DailySkuStats]) -> None:
    """Сохраняет агрегат в CSV с нужными колонками."""
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=OUTPUT_FIELDS)
        writer.writeheader()
        for row in rows:
            writer.writerow(
                {
                    "sku": row.sku,
                    "order_date": row.order_date,
                    "orders": row.orders,
                    "revenue": format_revenue(row.revenue),
                }
            )


def main() -> None:
    """Точка входа: загрузка, агрегация, запись результата."""
    if not INPUT_PATH.exists():
        raise SystemExit(
            f"Не найден {INPUT_PATH}. Положите выгрузку рядом со скриптом "
            "(можно скопировать из Данные_для_тестового_задания_1_1.csv)."
        )

    orders = load_orders(INPUT_PATH)
    rows = aggregate_daily_by_sku(orders)
    write_daily_by_sku(OUTPUT_PATH, rows)

    print(f"Уникальных заказов: {len(orders)}")
    print(f"Строк в {OUTPUT_PATH}: {len(rows)}")


if __name__ == "__main__":
    main()
