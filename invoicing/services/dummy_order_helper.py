# invoicing/services/dummy_order_helper.py

from decimal import Decimal
from django.contrib.sessions.models import Session
from invoicing.services.invoice_helper import invoice_helper
from main.models import Branch   # adjust import if needed


class DummyOrderProduct:
    def __init__(self, name="Dummy Product", qty=1, price=100, discount=0):
        self.product = None
        self.product_name = name
        self.quantity = qty
        self.sale_price = Decimal(price)
        self.discount = Decimal(discount)
        self.price_after_discount = Decimal(price) - Decimal(discount)


class DummyOrderService:
    def __init__(self, name="Dummy Service", qty=1, price=50, discount=0):
        self.service = None
        self.service_name = name
        self.quantity = qty
        self.sale_price = Decimal(price)
        self.discount = Decimal(discount)
        self.price_after_discount = Decimal(price) - Decimal(discount)
        self.employee = None


class DummyOrder:
    def __init__(
        self,
        request,                    # <-- NEW: needed to load branch from session
        order_id,
        description,
        base_document,
        certificate_pem,
        private_key_pem,
        cert_info,
        type_code,                  # 388 / 383 / 381
        instruction_note,
        certificate_base64,
        with_product=True,
        with_service=False
    ):
        self.id = order_id
        self.invoice_number = f"DUMMY-{order_id}"
        self.description = description

        # Certificate formats
        self.certificate_pem = certificate_pem
        self.certificate_base64 = certificate_base64
        self.private_key_pem = private_key_pem
        self.cert_info = cert_info

        # Invoice type (388 simplified, 383 debit, 381 credit)
        self.type_code = type_code
        self.instruction_note = instruction_note

        # UBL name attribute
        self.seller_id = "0200000"
        self.invoice_type_codename = "0200000"

        # Store original template
        self.base_document = base_document

        # Products/services
        self.products = []
        self.services = []

        if with_product:
            self.products.append(DummyOrderProduct())

        if with_service:
            self.services.append(DummyOrderService())

        # Totals
        self.total = sum([p.price_after_discount for p in self.products]) + \
                     sum([s.price_after_discount for s in self.services])

        self.tax = (self.total * Decimal("0.15")).quantize(Decimal("0.01"))
        self.grand_total = self.total + self.tax

        # ---------------------------------------------------------
        # LOAD BRANCH FROM SESSION
        # ---------------------------------------------------------
        branch_id = request.session.get("branch_id")
        self.branch = Branch.objects.get(id=branch_id)

        # ---------------------------------------------------------
        # CALL modify_xml() WITH REQUIRED STRUCTURE
        # ---------------------------------------------------------
        # Initial placeholders (ICV/PIH updated later by report_order)
        initial_icv = 1
        initial_pih = "0"

        self.xml_document = invoice_helper.modify_xml(
            self.base_document,          # base_document
            self.invoice_number,         # invoice_id
            self.invoice_type_codename,  # invoice_type_codename
            str(self.type_code),         # invoice_type_code_value
            initial_icv,                 # icv
            initial_pih,                 # pih
            self.instruction_note or "", # instruction_note
            self,                        # order
            self.branch                  # branch
        )


    # ---------------------------------------------------------
    # REQUIRED BY modify_xml() FOR PRODUCT/SERVICE LINES
    # ---------------------------------------------------------

    # ---------------------------------------------------------
    # REQUIRED BY modify_xml() FOR PRODUCT/SERVICE LINES
    # ---------------------------------------------------------
    @property
    def orderproduct_set(self):
        class Wrapper:
            def __init__(self, items):
                self._items = items
            def all(self):
                return self._items
        return Wrapper(self.products)

    @property
    def orderservice_set(self):
        class Wrapper:
            def __init__(self, items):
                self._items = items
            def all(self):
                return self._items
        return Wrapper(self.services)


