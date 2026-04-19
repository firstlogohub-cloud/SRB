from decimal import Decimal
from typing import Dict, Any, List, Optional
from django.db.models import Sum, Count, Avg, Min, Max, QuerySet
from django.core.exceptions import ValidationError
from django.db import models
from dateutil.relativedelta import relativedelta
from datetime import date, timedelta
import re
from .context_builder import ALLOWED_MODELS
from .query_schema import QueryPlan, MetricSpec


AGGREGATE_MAP = {
    "Sum": Sum,
    "Count": Count,
    "Avg": Avg,
    "Min": Min,
    "Max": Max,
}


def _clean_value(v):
    if isinstance(v, Decimal):
        return float(v)
    return v


def _get_model(model_name: str):
    model_cls = ALLOWED_MODELS.get(model_name)
    if not model_cls:
        raise ValidationError(f"Model '{model_name}' is not allowed.")
    return model_cls


def _get_model_field_names(model_cls) -> List[str]:
    """
    Return a list of field names that can be used as base for lookups.
    Includes:
    - Concrete fields
    - Reverse relation accessors (for related lookups)
    """
    names: List[str] = []
    for f in model_cls._meta.get_fields():
        if f.concrete and not f.auto_created:
            names.append(f.name)
        elif f.auto_created and not f.concrete:
            # reverse relations
            names.append(f.get_accessor_name())
    return names


def _apply_filters(qs: QuerySet, model_cls, filters: Dict[str, Any]) -> QuerySet:
    if not filters:
        return qs

    exact = filters.get("exact", {}) or {}
    range_filters = filters.get("range", {}) or {}
    date_range = filters.get("date_range", {}) or {}

    model_fields = set(_get_model_field_names(model_cls))

    # ---------------------------------------------------
    # EXACT FILTERS
    # ---------------------------------------------------
    cleanup_exact = {}
    for key, value in exact.items():
        base_field = key.split("__")[0]
        if base_field not in model_fields:
            raise ValidationError(f"Invalid filter field: {key}")

        try:
            field_obj = model_cls._meta.get_field(base_field)
        except Exception:
            field_obj = None

        if isinstance(field_obj, models.ForeignKey):
            if isinstance(value, str) and not value.isdigit():
                raise ValidationError(
                    f"Invalid ForeignKey filter value for '{key}': expected numeric ID, got {value!r}"
                )
            if isinstance(value, str):
                value = int(value)

        cleanup_exact[key] = value

    if cleanup_exact:
        qs = qs.filter(**cleanup_exact)

    # ---------------------------------------------------
    # RANGE FILTERS
    # ---------------------------------------------------
    for field_name, bounds in range_filters.items():
        base_field = field_name.split("__")[0]
        if base_field not in model_fields:
            raise ValidationError(f"Invalid range field: {field_name}")
        if "gte" in bounds:
            qs = qs.filter(**{f"{field_name}__gte": bounds["gte"]})
        if "lte" in bounds:
            qs = qs.filter(**{f"{field_name}__lte": bounds["lte"]})

    # ---------------------------------------------------
    # DATE RANGE FILTERS (FULLY FIXED)
    # ---------------------------------------------------
    if date_range:

        # CASE A — AI format: {"field": "date_created", "gte": ..., "lte": ...}
        if "field" in date_range:
            field = date_range.get("field")
            gte = date_range.get("gte")
            lte = date_range.get("lte")

            if not field:
                return qs

            base_field = field.split("__")[0]
            if base_field not in model_fields:
                raise ValidationError(f"Invalid date_range field: {field}")

            if gte:
                qs = qs.filter(**{f"{field}__gte": gte})
            if lte:
                qs = qs.filter(**{f"{field}__lte": lte})

            return qs

        # CASE B — Normalized format:
        # {"date_created": {"gte": ..., "lte": ...}}
        for field, bounds in date_range.items():

            if not isinstance(bounds, dict):
                continue

            base_field = field.split("__")[0]
            if base_field not in model_fields:
                raise ValidationError(f"Invalid date_range field: {field}")

            gte = bounds.get("gte")
            lte = bounds.get("lte")

            if gte:
                qs = qs.filter(**{f"{field}__gte": gte})
            if lte:
                qs = qs.filter(**{f"{field}__lte": lte})

    return qs


def _build_annotations(metrics: Dict[str, MetricSpec]):
    """
    Build a dict of annotations for Django annotate(**annotations).

    Each metric spec has:
        - aggregate: one of Sum, Count, Avg, Min, Max
        - field: a Django field path (can include related lookups)
    """
    annotations = {}
    for metric_name, spec in metrics.items():
        agg_name = spec["aggregate"]
        field = spec["field"]
        agg_cls = AGGREGATE_MAP.get(agg_name)
        if not agg_cls:
            raise ValidationError(f"Unsupported aggregate: {agg_name}")
        if not field or not isinstance(field, str):
            raise ValidationError(f"Invalid metric field for '{metric_name}'.")
        annotations[metric_name] = agg_cls(field)
    return annotations


def _apply_branch_filter(qs: QuerySet, model_cls, branch_id: Optional[int]) -> QuerySet:
    """
    If branch_id is provided and the model has a 'branch' ForeignKey,
    apply branch filtering.
    """
    if branch_id is None:
        return qs

    # Check if model has a 'branch' concrete field
    has_branch = any(
        f.name == "branch" and f.concrete and not f.auto_created
        for f in model_cls._meta.get_fields()
    )

    if has_branch:
        # Correct way to filter FK: use the field name, not field_id
        return qs.filter(branch=branch_id)

    return qs



def _apply_exclude_if_exists(
    qs: QuerySet,
    main_model_cls,
    exclude_spec: Dict[str, Any],
    resolve_timeframe_func,
) -> QuerySet:
    """
    Apply the exclude_if_exists operator.

    Structure:
    {
        "model": "<RelatedModel>",
        "join_field": "<fk_field_on_related_model>",
        "date_range": {
            "field": "<date_field_on_related_model>",
            "gte": "<timeframe_label>",
            "lte": "<timeframe_label>"
        }
    }
    """
    if not exclude_spec:
        return qs

    related_model_name = exclude_spec.get("model")
    join_field = exclude_spec.get("join_field")
    date_range = exclude_spec.get("date_range") or {}

    if not related_model_name or not join_field:
        # If spec is incomplete, do nothing rather than crash
        return qs

    related_model_cls = _get_model(related_model_name)
    related_qs = related_model_cls.objects.all()

    # Handle date_range on related model (with symbolic timeframe support)
    if isinstance(date_range, dict) and "field" in date_range:
        field_name = date_range.get("field")
        gte = date_range.get("gte")
        lte = date_range.get("lte")

        if field_name:
            filters = {}
            # Resolve symbolic labels if needed
            if isinstance(gte, str):
                start, end = resolve_timeframe_func(gte)
                if start:
                    filters[f"{field_name}__gte"] = start
                if end:
                    filters[f"{field_name}__lte"] = end
            if isinstance(lte, str):
                start, end = resolve_timeframe_func(lte)
                # Only overwrite if not already set from gte
                if start and f"{field_name}__gte" not in filters:
                    filters[f"{field_name}__gte"] = start
                if end:
                    filters[f"{field_name}__lte"] = end

            # If gte/lte were already concrete dates (not str)
            if not isinstance(gte, str) and gte is not None:
                filters[f"{field_name}__gte"] = gte
            if not isinstance(lte, str) and lte is not None:
                filters[f"{field_name}__lte"] = lte

            if filters:
                related_qs = related_qs.filter(**filters)

    # Determine the field to extract IDs from related model
    try:
        join_field_obj = related_model_cls._meta.get_field(join_field)
        if isinstance(join_field_obj, models.ForeignKey):
            values_field = f"{join_field}_id"
        else:
            values_field = join_field
    except Exception:
        # Fallback: try join_field as-is
        values_field = join_field

    related_ids = list(
        related_qs.values_list(values_field, flat=True).distinct()
    )

    if not related_ids:
        # No related records in timeframe → no one to exclude
        return qs

    # Exclude those IDs from the main model.
    # We assume join_field points to the main model's PK when used correctly.
    main_pk_name = main_model_cls._meta.pk.name
    exclude_filter = {f"{main_pk_name}__in": related_ids}
    return qs.exclude(**exclude_filter)


def execute_query_plan(plan: QueryPlan, branch_id: Optional[int] = None) -> Dict[str, Any]:
    """
    Given a validated query plan from the AI, execute it using Django ORM
    and return primitive JSON structures only.
    """

    from datetime import date, timedelta
    from calendar import monthrange

    # ---------------------------------------------------
    # TIMEFRAME RESOLVER
    # ---------------------------------------------------
    def _resolve_timeframe(label: str):
        """
        Convert symbolic timeframe labels into concrete date ranges.
        Supports:
        - Fixed labels (this month, last month, this year, last year, this week, last week)
        - Rolling windows: last X days/weeks/months/years (English + Arabic)
        """
        if not isinstance(label, str):
            return None, None

        import re
        from datetime import date, timedelta
        from dateutil.relativedelta import relativedelta
        from calendar import monthrange

        text = label.strip().lower()
        today = date.today()

        # ---------------------------------------------------
        # EXISTING FIXED LABELS (kept exactly as you wrote them)
        # ---------------------------------------------------

        # THIS MONTH
        if text in ["this month", "هذا الشهر", "first day of this month", "last day of this month"]:
            start = today.replace(day=1)
            last_day = monthrange(today.year, today.month)[1]
            end = today.replace(day=last_day)
            return start, end

        # LAST MONTH
        if text in ["last month", "الشهر الماضي"]:
            first_this_month = today.replace(day=1)
            last_last_month = first_this_month - timedelta(days=1)
            start = last_last_month.replace(day=1)
            end = last_last_month
            return start, end

        # THIS YEAR
        if text in ["this year", "هذه السنة"]:
            start = date(today.year, 1, 1)
            end = today
            return start, end

        # LAST YEAR
        if text in ["last year", "السنة الماضية", "العام الماضي"]:
            start = date(today.year - 1, 1, 1)
            end = date(today.year - 1, 12, 31)
            return start, end

        # THIS WEEK (Mon–Sun)
        if text in ["this week", "هذا الأسبوع"]:
            start = today - timedelta(days=today.weekday())
            end = today
            return start, end

        # LAST WEEK (Mon–Sun)
        if text in ["last week", "الأسبوع الماضي"]:
            end = today - timedelta(days=today.weekday() + 1)
            start = end - timedelta(days=6)
            return start, end

        # ---------------------------------------------------
        # NEW: ROLLING WINDOW — English (last X units)
        # ---------------------------------------------------
        m = re.match(r"last\s+(\d+)\s+(day|days|week|weeks|month|months|year|years)", text)
        if m:
            num = int(m.group(1))
            unit = m.group(2)

            if "day" in unit:
                start = today - timedelta(days=num)
            elif "week" in unit:
                start = today - timedelta(weeks=num)
            elif "month" in unit:
                start = today - relativedelta(months=num)
            elif "year" in unit:
                start = today - relativedelta(years=num)

            return start, today

        # ---------------------------------------------------
        # NEW: ROLLING WINDOW — Arabic (آخر X ...)
        # ---------------------------------------------------
        m = re.match(r"(?:آخر|منذ)\s+(\d+)\s+(يوم|أيام|أسبوع|أسابيع|شهر|أشهر|سنة|سنوات)", text)
        if m:
            num = int(m.group(1))
            unit = m.group(2)

            if unit in ["يوم", "أيام"]:
                start = today - timedelta(days=num)
            elif unit in ["أسبوع", "أسابيع"]:
                start = today - timedelta(weeks=num)
            elif unit in ["شهر", "أشهر"]:
                start = today - relativedelta(months=num)
            elif unit in ["سنة", "سنوات"]:
                start = today - relativedelta(years=num)

            return start, today

        # ---------------------------------------------------
        # Unknown label → let caller handle it
        # ---------------------------------------------------
        return None, None

    # ---------------------------------------------------
    # START NORMAL EXECUTION
    # ---------------------------------------------------

    model_name = plan.get("model")
    if not model_name:
        raise ValidationError("Query plan missing 'model'.")

    model_cls = _get_model(model_name)
    qs = model_cls.objects.all()

    # Enforce branch scoping
    qs = _apply_branch_filter(qs, model_cls, branch_id)

    # Apply filters
    filters = plan.get("filters") or {}

    # ---------------------------------------------------
    # NORMALIZE date_range FORMAT (CRITICAL FIX)
    # ---------------------------------------------------
    date_range = filters.get("date_range") or {}

    # Case: AI returned {"field": "date_created", "gte": "...", "lte": "..."}
    if isinstance(date_range, dict) and "field" in date_range:
        field_name = date_range["field"]
        gte = date_range.get("gte")
        lte = date_range.get("lte")

        filters["date_range"] = {
            field_name: {
                "gte": gte,
                "lte": lte
            }
        }

    # Reload normalized date_range
    date_range = filters.get("date_range") or {}

    # ---------------------------------------------------
    # PATCH DATE_RANGE BEFORE APPLYING FILTERS
    # ---------------------------------------------------
    for field, bounds in date_range.items():

        # bounds must be a dict
        if not isinstance(bounds, dict):
            continue

        gte = bounds.get("gte")
        lte = bounds.get("lte")

        # Handle symbolic timeframe labels
        if isinstance(gte, str):
            start, end = _resolve_timeframe(gte)
            if start:
                bounds["gte"] = start
            if end:
                bounds["lte"] = end

        if isinstance(lte, str):
            start, end = _resolve_timeframe(lte)
            if start:
                bounds["gte"] = start
            if end:
                bounds["lte"] = end

    # Now apply filters normally
    qs = _apply_filters(qs, model_cls, filters)

    # ---------------------------------------------------
    # APPLY NEGATIVE-ACTIVITY OPERATOR (exclude_if_exists)
    # ---------------------------------------------------
    exclude_spec = plan.get("exclude_if_exists") or {}
    if exclude_spec:
        qs = _apply_exclude_if_exists(qs, model_cls, exclude_spec, _resolve_timeframe)

    # Extract plan parts
    metrics = plan.get("metrics") or {}
    group_by = plan.get("group_by") or []
    order_by = plan.get("order_by") or []
    limit = plan.get("limit") or 100

    # Helper: Decimal → float (shadowing outer is fine)
    def _clean_value(v):
        if isinstance(v, Decimal):
            return float(v)
        return v

    # ---------------------------------------------------
    # NORMALIZE order_by INTO DJANGO FORMAT
    # ---------------------------------------------------
    normalized_order_by = []

    for item in order_by:

        # Case 1: {"field": "...", "order": "..."}
        if isinstance(item, dict) and "field" in item:
            field = item.get("field")
            direction = item.get("order", "asc").lower()
            if direction == "desc":
                normalized_order_by.append(f"-{field}")
            else:
                normalized_order_by.append(field)

        # Case 2: WRONG FORMAT {"total": "DESC"}
        elif isinstance(item, dict) and len(item) == 1:
            field, direction = list(item.items())[0]
            direction = str(direction).lower()
            if direction == "desc":
                normalized_order_by.append(f"-{field}")
            else:
                normalized_order_by.append(field)

        # Case 3: ["field", "desc"]
        elif isinstance(item, (list, tuple)) and len(item) == 2:
            field, direction = item
            direction = str(direction).lower()
            if direction == "desc":
                normalized_order_by.append(f"-{field}")
            else:
                normalized_order_by.append(field)

        # Case 4: Already normalized ("field" or "-field")
        elif isinstance(item, str):
            normalized_order_by.append(item)

        # Case 5: Anything else → ignore
        else:
            continue

    # ---------------------------------------------------
    # METRICS (AGGREGATION)
    # ---------------------------------------------------
    if metrics:
        annotations = _build_annotations(metrics)

        if group_by:
            model_fields = {
                f.name for f in model_cls._meta.get_fields()
                if f.concrete and not f.auto_created
            }
            for field in group_by:
                if field not in model_fields:
                    raise ValidationError(f"Invalid group_by field: {field}")

            qs = qs.values(*group_by).annotate(**annotations)

        else:
            qs = qs.aggregate(**annotations)
            cleaned = {k: _clean_value(v) for k, v in qs.items()
            }
            return {"results": cleaned}

        if normalized_order_by:
            qs = qs.order_by(*normalized_order_by)

        if limit:
            qs = qs[:limit]

        # FK NAME RESOLUTION
        employee_map = {}
        service_map = {}
        customer_map = {}

        if "employee" in group_by:
            from main.models import Employee
            employee_map = {e.id: e.name for e in Employee.objects.all()}

        if "service" in group_by:
            from main.models import Service
            service_map = {s.id: s.name for s in Service.objects.all()}

        if "customer" in group_by:
            from main.models import Customer
            customer_map = {c.id: c.name for c in Customer.objects.all()}

        cleaned = []
        for row in qs:
            new_row = {}
            for k, v in row.items():
                if k == "employee":
                    new_row[k] = employee_map.get(v, v)
                elif k == "service":
                    new_row[k] = service_map.get(v, v)
                elif k == "customer":
                    new_row[k] = customer_map.get(v, v)
                else:
                    new_row[k] = _clean_value(v)
            cleaned.append(new_row)

        return {"results": cleaned}

    # ---------------------------------------------------
    # NO METRICS → LIST OBJECTS
    # ---------------------------------------------------
    if normalized_order_by:
        qs = qs.order_by(*normalized_order_by)

    if limit:
        qs = qs[:limit]

    # Special case: negative-activity queries → names only
    negative_models = {"Customer", "Service", "Employee", "Product", "Branch"}
    if plan.get("exclude_if_exists") and model_cls.__name__ in negative_models:
        names = list(qs.values_list("name", flat=True))
        return {"results": names}

    # Default: full object dump
    data = []
    fields = [
        f.name for f in model_cls._meta.get_fields()
        if f.concrete and not f.auto_created
    ]

    for obj in qs:
        row = {}
        for field in fields:
            value = getattr(obj, field, None)
            if isinstance(value, (int, float, str, bool)) or value is None:
                row[field] = value
            else:
                row[field] = str(value)
        data.append(row)

    return {"results": data}
