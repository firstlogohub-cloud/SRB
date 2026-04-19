# invoicing/models.py
import base64
from django.db import models
from django.utils.translation import gettext_lazy as _
from django.utils import timezone

from main.models import Order


# invoicing/models.py

class ZatcaConfig(models.Model):
    """
    One per tenant (Salon). Stores onboarding + reporting credentials.
    B2C simplified invoices → reporting only (no clearance).
    """

    is_active = models.BooleanField(default=False)

    # --- Onboarding fields ---
    otp = models.CharField(max_length=10, blank=True, null=True)
    csr_pem = models.TextField(blank=True, null=True)
    private_key_pem = models.TextField(blank=True, null=True)
    certificate_pem = models.TextField(blank=True, null=True)

    # Returned by ZATCA after CSR + OTP
    csid = models.TextField(blank=True, null=True)     # binarySecurityToken
    secret = models.TextField(blank=True, null=True)   # secret
    compliance_request_id = models.TextField(blank=True, null=True)

    production_csid = models.TextField(blank=True, null=True)
    production_secret = models.TextField(blank=True, null=True)

    request_timestamp = models.DateTimeField(blank=True, null=True)

    onboarding_status = models.CharField(
        max_length=50,
        choices=(
            ('not_started', 'Not started'),
            ('otp_received', 'OTP received'),
            ('csr_generated', 'CSR generated'),
            ('submitted', 'Submitted to ZATCA'),
            ('approved', 'Approved'),
            ('failed', 'Failed'),
        ),
        default='not_started',
    )
    last_error = models.TextField(blank=True, null=True)

    # Device metadata
    device_id = models.CharField(max_length=64, blank=True, null=True)

    # --- Simulation URLs (B2C simplified only) ---
    reporting_url = models.URLField(
        blank=True,
        null=True,
        default="https://gw-fatoora.zatca.gov.sa/e-invoicing/core/invoices/reporting/single",
    )

    # Optional: Simulation compliance checks (not required for B2C)
    compliance_checks_url = models.URLField(
        blank=True,
        null=True,
        default="https://gw-fatoora.zatca.gov.sa/e-invoicing/core/compliance/invoices",
    )

    # Production URL placeholder (not used now, but future‑proof)
    production_csid_url = models.URLField(
        blank=True,
        null=True,
        default="https://gw-fatoora.zatca.gov.sa/e-invoicing/core/compliance",
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"ZATCA Config (active={self.is_active})"



class Invoice(models.Model):
    """
    ZATCA invoice linked to your existing Order.
    """

    class ZatcaStatus(models.TextChoices):
        PENDING = 'pending', _('Pending')
        REPORTED = 'reported', _('Reported')
        FAILED = 'failed', _('Failed')

    order = models.OneToOneField(
        Order,
        on_delete=models.PROTECT,
        related_name='invoice',
    )

    uuid = models.CharField(max_length=64, unique=True)
    invoice_number = models.CharField(max_length=100)
    invoice_hash = models.TextField(blank=True, null=True)
    issue_datetime = models.DateTimeField(default=timezone.now)

    # Totals
    total_excluding_vat = models.DecimalField(max_digits=10, decimal_places=2)
    total_vat = models.DecimalField(max_digits=10, decimal_places=2)
    total_including_vat = models.DecimalField(max_digits=10, decimal_places=2)
    currency = models.CharField(max_length=3, default='SAR')

    # XML + QR
    xml_string = models.TextField()
    qr_data = models.TextField(blank=True, null=True)

    # ZATCA reporting
    zatca_status = models.CharField(
        max_length=20,
        choices=ZatcaStatus.choices,
        default=ZatcaStatus.PENDING,
    )
    zatca_request_id = models.TextField(blank=True, null=True)
    zatca_response_body = models.TextField(blank=True, null=True)
    zatca_error_message = models.TextField(blank=True, null=True)

    # ---------------------------------------------------------
    # NEW FIELDS FOR AUTO-INCREMENT ICV + PIH
    # ---------------------------------------------------------

    # ICV = Invoice Counter Value (1,2,3,...)
    icv = models.PositiveIntegerField(default=0)

    # PIH = Previous Invoice Hash (Base64 SHA256)
    # First invoice uses "0"
    # pih = models.TextField(default="0")
    pih = models.TextField(default=base64.b64encode(b"0").decode())
    invoice_code = models.CharField(max_length=10, null=True)

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Invoice {self.uuid} for Order {self.order_id}"

    # ---------------------------------------------------------
    # AUTO-INCREMENT LOGIC
    # ---------------------------------------------------------
    def save(self, *args, **kwargs):
        """
        Auto-assign ICV and PIH only when creating a NEW invoice.
        """
        if not self.pk:  # Only on first save (new invoice)
            # 1. Get last invoice for this tenant (django-tenants handles schema)
            last_invoice = Invoice.objects.order_by('-icv').first()

            if last_invoice:
                # Auto-increment ICV
                self.icv = last_invoice.icv + 1

                # PIH = previous invoice's invoiceHash (stored in xml or DB)
                # If you store invoiceHash in xml_string, extract it:
                from invoicing.services.invoice_helper import invoice_helper
                invoice_hash, _ = invoice_helper.extract_invoice_hash_and_base64_qr_code(
                    last_invoice.xml_string
                )
                self.pih = invoice_hash or base64.b64encode(b"0").decode()
            else:
                # First invoice ever
                self.icv = 1
                self.pih = base64.b64encode(b"0").decode()

        super().save(*args, **kwargs)