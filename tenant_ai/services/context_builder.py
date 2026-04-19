from typing import Dict, Any, Type
from django.db import models

from main.models import (
    Branch, Customer, Product, Service, Employee,
    Order, OrderProduct, OrderService, Commission
)


ALLOWED_MODELS: Dict[str, Type[models.Model]] = {
    "Employee": Employee,
    "Order": Order,
    "OrderService": OrderService,
    "OrderProduct": OrderProduct,
    "Commission": Commission,
    "Branch": Branch,
    "Customer": Customer,
    "Product": Product,
    "Service": Service,
}


def _field_type(field: models.Field) -> str:
    from django.db.models import (
        CharField, TextField, IntegerField, BooleanField, DateField,
        DateTimeField, DecimalField, ForeignKey, ManyToManyField,
        UUIDField,
    )

    if isinstance(field, CharField):
        return "String"
    if isinstance(field, TextField):
        return "Text"
    if isinstance(field, IntegerField):
        return "Integer"
    if isinstance(field, BooleanField):
        return "Boolean"
    if isinstance(field, DateField) and not isinstance(field, DateTimeField):
        return "Date"
    if isinstance(field, DateTimeField):
        return "DateTime"
    if isinstance(field, DecimalField):
        return "Decimal"
    if isinstance(field, UUIDField):
        return "UUID"
    if isinstance(field, ForeignKey):
        return "ForeignKey"
    if isinstance(field, ManyToManyField):
        return "ManyToMany"
    return field.get_internal_type()


def build_model_context():
    from main.models import (
        Branch, Customer, Product, Service, Employee,
        Order, OrderProduct, OrderService, Commission
    )

    MODELS = {
        "Branch": Branch,
        "Customer": Customer,
        "Product": Product,
        "Service": Service,
        "Employee": Employee,
        "Order": Order,
        "OrderProduct": OrderProduct,
        "OrderService": OrderService,
        "Commission": Commission,
    }

    context = {}

    for name, model in MODELS.items():
        fields = []
        for field in model._meta.get_fields():
            # include only concrete fields + id
            if field.concrete or field.name == "id":
                fields.append(field.name)

        context[name] = fields

    return {"models": context}

