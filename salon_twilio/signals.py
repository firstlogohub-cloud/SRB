from django.db.models.signals import post_save
from django.dispatch import receiver

from django_tenants.utils import get_tenant

from main.models import Order
from .models import WhatsAppTemplate
from .services import get_template_for_tenant
from .tasks import generate_invoice_pdf_and_send_task


@receiver(post_save, sender=Order)
def send_invoice_on_order_created(sender, instance, created, **kwargs):
    if not created:
        return

    order = instance
    customer = getattr(order, "customer", None)
    if customer is None or not getattr(customer, "phone_number", None):
        return

    tenant = instance.tenant
    if tenant is None:
        return

    template = get_template_for_tenant(
        tenant, WhatsAppTemplate.TEMPLATE_TYPE_PDF_INVOICE
    )
    if template is None:
        return

    generate_invoice_pdf_and_send_task.delay(
        instance._state.db,
        order.id,
    )
