from typing import List, Dict, Any, Optional
from typing_extensions import Literal,TypedDict


AggregateType = Literal["Sum", "Count", "Avg", "Min", "Max"]


class DateRange(TypedDict, total=False):
    # Django lookup path, including related fields, e.g.
    # "date_created" on Order, or "orderservice__order__date_created"
    field: str
    gte: str  # ISO datetime/date string
    lte: str


class MetricSpec(TypedDict):
    # Aggregate to apply (Sum, Count, Avg, Min, Max)
    aggregate: AggregateType
    # Django field path, can include related lookups:
    # e.g. "total", "price_after_discount", "orderservice__price_after_discount"
    field: str


class FiltersSpec(TypedDict, total=False):
    # Exact-match filters; keys are Django filter lookups:
    # e.g. {"branch_id": 3, "payment_method": "cash payment"}
    # or with related lookups:
    # {"orderservice__order__date_created__year": 2024}
    exact: Dict[str, Any]
    # Range filters for numeric/decimal fields:
    # {"total": {"gte": 0, "lte": 1000}}
    range: Dict[str, Dict[str, Any]]
    # Single date/datetime range on one field (can be related path)
    date_range: DateRange


class QueryPlan(TypedDict, total=False):
    # High-level description of what the user wants, optional
    intent: str

    # Base Django model to query, must be one of ALLOWED_MODELS
    # e.g. "Order", "OrderService", "Employee"
    model: str

    # Filters to apply before aggregation
    filters: FiltersSpec

    # Metrics to compute; keys are output metric names,
    # values describe aggregate and field path
    metrics: Dict[str, MetricSpec]

    # Group-by fields (on the base model) for aggregation,
    # e.g. ["id", "name"] on Employee
    group_by: List[str]

    # Ordering for the results; standard Django order_by fields,
    # e.g. ["-service_revenue"]
    order_by: List[str]

    # Max number of rows to return (for grouped queries or listings)
    limit: int

    # Optional free-text notes from the AI (ignored by executor)
    notes: Optional[str]
