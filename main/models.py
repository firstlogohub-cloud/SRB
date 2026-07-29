# main/models.py (tenant app)
from django.db import models
from django.utils.translation import gettext_lazy as _
from django.core.validators import MinValueValidator, MaxValueValidator
from django.conf import settings
from members.models import CustomUser
from tenants.models import Salon
import uuid

# migration done
class Image(models.Model):
    image = models.ImageField(_('image'), upload_to="services", null=True, blank=True)

# migration done
class Branch(models.Model):
    MALE = 'male'
    FEMALE = 'female'
    GENDER_TYPE = [(MALE, _('male')), (FEMALE, _('female'))]

    class Meta:
        verbose_name_plural = "branches"

    name = models.CharField(max_length=150)
    salon = models.ForeignKey(Salon, on_delete=models.CASCADE,null=True, blank=True)
    location = models.CharField(max_length=255, null=True, blank=True)
    street_name = models.CharField( max_length=255, blank=True, null=True, help_text="Street name of the branch" )
    building_number = models.CharField( max_length=4, blank=True, null=True, help_text="Building number (must be 4 digits for ZATCA)" )
    city_name = models.CharField( max_length=100, blank=True, null=True, help_text="City name" )
    city_subdivision = models.CharField( max_length=100, blank=True, null=True, help_text="District name" )
    postal_code = models.CharField( max_length=5, blank=True, null=True, help_text="Postal code (must be 5 digits for ZATCA)" )
    gender_type = models.CharField(_('gender_type'), max_length=10, choices=GENDER_TYPE, default=MALE)
    banner = models.ImageField(_('banner'), upload_to="banners", blank=True, null=True)
    description = models.TextField(_('description'), max_length=2000, null=True, blank=True)
    slug = models.SlugField(_('slug'), max_length=200, null=True, unique=True)
    booking_status = models.BooleanField(_('booking_enabled'), default=True)
    lat = models.CharField(max_length=150, null=True, blank=True)
    longt = models.CharField(max_length=150, null=True, blank=True)
    date_from = models.DateField(null=True, blank=True)
    date_to = models.DateField(null=True, blank=True)
    status = models.BooleanField(_('status'), default=True)

    def __str__(self):
        return self.name
    
# migration done
class Customer(models.Model):
    REGULAR = "regular"
    VIP = "vip"
    FOLLOW_UP = "follow_up"
    GENDER_MALE = "male"
    GENDER_FEMALE = "female"
    CUSTOMER_LEVEL = [
        (REGULAR, _("Regular")),
        (VIP, _("VIP")),
        (FOLLOW_UP, _("Needs follow-up")),
    ]
    GENDER_CHOICES = [
        (GENDER_MALE, _("Male")),
        (GENDER_FEMALE, _("Female")),
    ]

    name = models.CharField(_('name'), max_length=50, null=True, blank=True)
    phone = models.CharField(_('phone'), max_length=14)
    user = models.ForeignKey(CustomUser, on_delete=models.SET_NULL,null=True)
    branch = models.ManyToManyField(Branch, verbose_name=_('branch'))
    gender = models.CharField(_("gender"), max_length=10, choices=GENDER_CHOICES, blank=True, null=True)
    birth_date = models.DateField(_("birth date"), blank=True, null=True)
    customer_level = models.CharField(_("customer level"), max_length=20, choices=CUSTOMER_LEVEL, default=REGULAR, null=True, blank=True)
    tags = models.CharField(_("tags"), max_length=255, null=True, blank=True)
    notes = models.TextField(_("notes"), null=True, blank=True)
    whatsapp_opt_out = models.BooleanField(_("do not send marketing WhatsApp messages"), default=False, null=True, blank=True)

    def __str__(self):
        return self.name or "default customer"

# migration done
class Product(models.Model):
    CARTON = 'carton'
    UNIT = 'unit'
    UNIT_TYPE = [(CARTON, _('carton')), (UNIT, _('unit'))]

    name = models.CharField(_('Name'), max_length=50)
    image = models.ImageField(_('image'), upload_to="products", null=True, blank=True)
    unit_type = models.CharField(_('unit_type'), max_length=100, choices=UNIT_TYPE, default=UNIT)
    carton_items_count = models.PositiveIntegerField(_("carton_items_count"), default=1)
    sale_price = models.DecimalField(_('sale_price'), max_digits=10, decimal_places=2)
    purchase_price = models.DecimalField(_('purchase_price'), max_digits=10, decimal_places=2, default=0)
    branch = models.ForeignKey(Branch, verbose_name=_('branch'), on_delete=models.SET_NULL, null=True, blank=True)

    def __str__(self):
        return self.name

# migration done
class Service(models.Model):
    name = models.CharField(_('name'), max_length=100)
    image = models.ForeignKey(Image, on_delete=models.SET_NULL, null=True, blank=True)
    price = models.DecimalField(max_digits=10, decimal_places=2)
    branch = models.ForeignKey(Branch, on_delete=models.SET_NULL, null=True, blank=True)
    duration = models.IntegerField(null=True, default=10)

    def __str__(self):
        return self.name

# migration done
class Provider(models.Model):
    name = models.CharField(_('name'), max_length=50)
    phone = models.CharField(_('phone'), max_length=20, null=True, blank=True)
    tax_number = models.BigIntegerField(_("tax_number"), default=0)

    def __str__(self):
        return self.name

# migration done
class IncidentalProduct(models.Model):
    name = models.CharField(_('Name'), max_length=50)
    sale_price = models.DecimalField(_('purchase_price'), max_digits=10, decimal_places=2, default=1)
    branch = models.ForeignKey(Branch, verbose_name=_('branch'), on_delete=models.SET_NULL, null=True, blank=True)

    def __str__(self):
        return self.name

# migration done
# fixed datetime
class IncidentalPurchase(models.Model):
    WITH_VAT = 'with vat'
    WITHOUT_VAT = 'without vat'
    VAT_STATUS = [(WITH_VAT, _('with vat')), (WITHOUT_VAT, _('without vat'))]

    provider = models.ForeignKey(Provider, verbose_name=_('provider'), on_delete=models.SET_NULL, null=True, blank=True)
    user_id = models.IntegerField(null=True, blank=True)
    date_created = models.DateTimeField(_('date_created'), auto_now=True, null=True)
    vat_status = models.CharField(_("vat status"), max_length=50, choices=VAT_STATUS, default=WITHOUT_VAT)
    vat_amount = models.DecimalField(_('vat'), max_digits=10, decimal_places=2, default=0)
    total_ex_vat = models.DecimalField(_('total'), max_digits=10, decimal_places=2, default=0)
    total = models.DecimalField(_('total'), max_digits=10, decimal_places=2, default=0)
    product = models.ManyToManyField(IncidentalProduct, verbose_name=_('products'), through="IncidentalPurchaseProduct")
    discount = models.DecimalField(_('discount_amount'), max_digits=10, decimal_places=2, blank=True, default=0)
    branch = models.ForeignKey(Branch, verbose_name=_('branch'), on_delete=models.SET_NULL, null=True, blank=True)
    shift = models.ForeignKey("Shift", verbose_name=_('shift'), on_delete=models.SET_NULL, null=True, blank=True)

# migration done
class IncidentalPurchaseProduct(models.Model):
    product = models.ForeignKey(IncidentalProduct, on_delete=models.SET_NULL, null=True)
    product_name = models.CharField(max_length=100, null=True)
    incidental_purchase = models.ForeignKey(IncidentalPurchase, on_delete=models.CASCADE, default=None)
    quantity = models.IntegerField(_("quantity"))
    price = models.DecimalField(_('price'), max_digits=10, decimal_places=2, null=True)

    class Meta:
        db_table = "main_incidental_purchase_product"

# migration done
# fixed datetime
class Purchase(models.Model):
    WITH_VAT = 'with vat'
    WITHOUT_VAT = 'without vat'
    VAT_STATUS = [(WITH_VAT, _('with vat')), (WITHOUT_VAT, _('without vat'))]

    provider = models.ForeignKey(Provider, verbose_name=_('provider'), on_delete=models.SET_NULL, null=True, blank=True)
    user_id = models.IntegerField(null=True, blank=True)
    date_created = models.DateTimeField(_('date_created'), auto_now_add=True, null=True)
    vat_status = models.CharField(_("vat status"), max_length=50, choices=VAT_STATUS, default=WITHOUT_VAT)
    vat_amount = models.DecimalField(_('vat'), max_digits=10, decimal_places=2, default=0)
    total_ex_vat = models.DecimalField(_('total'), max_digits=10, decimal_places=2, default=0)
    total = models.DecimalField(_('total'), max_digits=10, decimal_places=2, default=0)
    product = models.ManyToManyField(Product, verbose_name=_('products'), through="PurchaseProduct")
    discount = models.DecimalField(_('discount_amount'), max_digits=10, decimal_places=2, blank=True, default=0)
    branch = models.ForeignKey(Branch, verbose_name=_('branch'), on_delete=models.SET_NULL, null=True, blank=True)
    shift = models.ForeignKey("Shift", verbose_name=_('shift'), on_delete=models.SET_NULL, null=True, blank=True)

# migration done
class PurchaseProduct(models.Model):
    product = models.ForeignKey(Product, on_delete=models.SET_NULL, null=True)
    product_name = models.CharField(max_length=100, null=True)
    purchase = models.ForeignKey(Purchase, on_delete=models.CASCADE, default=None)
    quantity = models.IntegerField(_("quantity"))
    price = models.DecimalField(_('price'), max_digits=10, decimal_places=2, null=True)

    class Meta:
        db_table = "main_purchase_product"

# migration done
# fixed datetime
class Employee(models.Model):
    COMMISSION_ONLY = 'only commission'
    SALARY_ONLY = 'only salary'
    SALARY_COMMISSION = 'salary and commission'
    DEAL_TYPE = [(COMMISSION_ONLY, _('only commission')), (SALARY_ONLY, _('only salary')), (SALARY_COMMISSION, _('salary and commission'))]

    FIXED_COMMISSION = 'fixed commission'
    COMMISSION_TYPE = [(FIXED_COMMISSION, _('fixed commission'))]

    EMPLOYEE_RESPONSIBLE = 'Employee will pay for id, heath card and insurance costs'
    SALON_RESPONSIBLE = 'Salon will pay for id, heath card and insurance costs'
    COST_RESPONSIBLE = [(EMPLOYEE_RESPONSIBLE, EMPLOYEE_RESPONSIBLE), (SALON_RESPONSIBLE, SALON_RESPONSIBLE)]

    BARBER = 'barber'
    MASSAGE = 'massage specialist'
    BODYCARE = 'bodycare and manicare'
    LABOR = 'labor'
    REPRESENTATIVE = 'representative'
    BRANCH_MANAGER = 'branch manager'
    POSITION = [
        (BARBER, _('barber')),
        (MASSAGE, _('massage specialist')),
        (BODYCARE, _('bodycare and manicare')),
        (LABOR, _('labor')),
        (BRANCH_MANAGER, _('branch manager')),
        (REPRESENTATIVE, _('representative')),
    ]

    ACTIVE = 'active'
    INACTIVE = 'inactive'
    STATUS = [(ACTIVE, _('active')), (INACTIVE, _('inactive'))]

    name = models.CharField(_('Name'), max_length=100)
    id_number = models.CharField(_('id_number'), max_length=50, null=True, blank=True)
    id_expiration = models.DateField(_('id_expiration'), null=True, blank=True)
    health_card = models.CharField(_('health_card'), max_length=50, null=True, blank=True)
    health_card_expiration = models.DateField(_('health_card_expiration_date'), null=True, blank=True)
    position = models.CharField(_('position'), max_length=100, choices=POSITION, default=BARBER)
    deal_type = models.CharField(_('deal_type'), max_length=50, choices=DEAL_TYPE, default=SALARY_ONLY)
    salary = models.DecimalField(_('salary'), max_digits=10, decimal_places=2, null=True, blank=True)
    commission_type = models.CharField(_('extra_commission_type'), max_length=50, choices=COMMISSION_TYPE, null=True, blank=True)
    fixed_commission = models.IntegerField(_('fixed_commission'), validators=[MinValueValidator(0), MaxValueValidator(100)], null=True, blank=True)
    daily_commission = models.IntegerField(_('daily_commission'), validators=[MinValueValidator(0), MaxValueValidator(100)], null=True, blank=True)
    monthly_commission = models.IntegerField(_('monthly_commission'), validators=[MinValueValidator(0), MaxValueValidator(100)], null=True, blank=True)
    daily_target = models.DecimalField(_('daily_target'), max_digits=10, decimal_places=2, null=True, blank=True)
    monthly_target = models.DecimalField(_('monthly_target'), max_digits=10, decimal_places=2, null=True, blank=True)
    product_sale_commission = models.IntegerField(_('product_sale_commission'), validators=[MinValueValidator(0), MaxValueValidator(100)], null=True, blank=True)
    total_income_target = models.DecimalField(_('total_income_target'), max_digits=10, decimal_places=2, null=True, blank=True)
    total_income_commission = models.IntegerField(_('total_income_commission'), validators=[MinValueValidator(0), MaxValueValidator(100)], null=True, blank=True)
    id_cost = models.DecimalField(_('id_cost'), max_digits=10, decimal_places=2, null=True, blank=True)
    health_card_cost = models.DecimalField(_('health_card_cost'), max_digits=10, decimal_places=2, null=True, blank=True)
    insurance_cost = models.DecimalField(_('insurance_cost'), max_digits=10, decimal_places=2, null=True, blank=True)
    cost_responsible = models.CharField(_('cost_responsible'), max_length=300, choices=COST_RESPONSIBLE, default=SALON_RESPONSIBLE)
    branch = models.ForeignKey(Branch, verbose_name=_('branch'), on_delete=models.SET_NULL, null=True, blank=True)
    join_date = models.DateTimeField(auto_now_add=True, null=True)
    status = models.CharField(_('status'), max_length=300, choices=STATUS, default=ACTIVE)
    booking_enabled = models.BooleanField(_('booking enabled'), default=True)

    def __str__(self):
        return self.name

# migration done
# fixed datetime
class Commission(models.Model):
    employee = models.ForeignKey(Employee, related_name="employee_id", on_delete=models.SET_NULL, null=True)
    commission_amount = models.DecimalField(max_digits=10, decimal_places=4)
    paid_amount = models.DecimalField(max_digits=10, decimal_places=4)
    remaining = models.DecimalField(max_digits=10, decimal_places=4)
    date = models.DateTimeField(auto_now_add=True)
    order = models.ForeignKey("Order", verbose_name="order", on_delete=models.CASCADE, null=True)
    branch = models.ForeignKey(Branch, verbose_name="branch", on_delete=models.SET_NULL, null=True)
    shift = models.ForeignKey("Shift", verbose_name="shift", on_delete=models.SET_NULL, null=True)

# migration done
# fixed datetime
class CommissionArchive(models.Model):
    employee = models.ForeignKey(Employee, on_delete=models.SET_NULL, null=True)
    commission_amount = models.DecimalField(max_digits=10, decimal_places=4)
    paid_amount = models.DecimalField(max_digits=10, decimal_places=4)
    remaining = models.DecimalField(max_digits=10, decimal_places=4)
    date = models.DateTimeField(auto_now_add=True)
    order = models.ForeignKey("Order", verbose_name="order", on_delete=models.CASCADE, null=True)
    branch = models.ForeignKey(Branch, verbose_name="branch", on_delete=models.SET_NULL, null=True)
    shift = models.ForeignKey("Shift", verbose_name="shift", on_delete=models.SET_NULL, null=True)
    commission = models.ForeignKey("Commission", verbose_name="commission", on_delete=models.SET_NULL, null=True)

# migration done
# datetime fixed
class Order(models.Model):
    class IsBooking(models.TextChoices):
        ONE = '1', _('one')
        ZERO = '0', _('zero')

    def increment_invoice_number():
        last_invoice = Order.objects.all().order_by('id').last()
        if not last_invoice:
            return 'INV1001'
        invoice_no = last_invoice.invoice_no
        invoice_int = int(invoice_no.split('INV')[-1])
        new_invoice_int = invoice_int + 1
        new_invoice_no = 'INV' + str(new_invoice_int)
        return new_invoice_no

    CASH = 'cash payment'
    ONLINE = 'online payment'
    PAYMENT_METHOD = [(CASH, 'cash payment'), (ONLINE, 'online payment')]

    customer = models.ForeignKey(Customer, verbose_name=_('customer'), on_delete=models.SET_NULL, null=True)
    user = models.ForeignKey(CustomUser, verbose_name=_('user'), on_delete=models.SET_NULL, null=True)
    employee = models.ForeignKey(Employee, verbose_name=_('employee'), on_delete=models.SET_NULL, null=True)
    representative_employee = models.ForeignKey(Employee, related_name="representative_employee", verbose_name=_('representative_employee'), on_delete=models.SET_NULL, null=True)
    date_created = models.DateTimeField(_('date_created'),auto_now_add=True, null=True)
    vat_amount = models.DecimalField(_('vat'), max_digits=10, decimal_places=2, default=0)
    total_ex_vat = models.DecimalField(_('total'), max_digits=10, decimal_places=2, default=0)
    total = models.DecimalField(_('total'), max_digits=10, decimal_places=2, default=0)
    payment_method = models.CharField(_('payment_method'), max_length=50, choices=PAYMENT_METHOD)
    product = models.ManyToManyField(Product, verbose_name=_('products'), through="OrderProduct")
    service = models.ManyToManyField(Service, verbose_name=_('services'), through="OrderService")
    discount = models.DecimalField(_('discount_amount'), max_digits=10, decimal_places=2, blank=True, default=0)
    tips = models.DecimalField(_('tips'), max_digits=10, decimal_places=2, blank=True, default=0)
    tips_payment_method = models.CharField(_('tips_payment_method'), max_length=50, choices=PAYMENT_METHOD, null=True, blank=True)
    branch = models.ForeignKey(Branch, verbose_name=_('branch'), on_delete=models.SET_NULL, null=True)
    invoice_no = models.CharField(max_length=500, default=increment_invoice_number, null=True, blank=True)
    employee_commission = models.DecimalField(_('commission'), max_digits=10, decimal_places=2, default=0)
    representative_commission = models.DecimalField(_('representative_commission'), max_digits=10, decimal_places=2, default=0)
    branch_manager_commission = models.DecimalField(_('commission'), max_digits=10, decimal_places=2, default=0)
    shift = models.ForeignKey("Shift", verbose_name=_('shift'), on_delete=models.SET_NULL, null=True)
    receipt = models.FileField(upload_to='receipts', null=True, blank=True)
    profit = models.DecimalField(_('profit'), max_digits=10, decimal_places=2, default=0)
    is_booking = models.CharField(max_length=2, choices=IsBooking.choices, default=IsBooking.ZERO, null=True)
    invoice_number = models.UUIDField(default=uuid.uuid4, editable=False)
    order_number = models.IntegerField(null=True)
    status = models.CharField(max_length=50, null=True, blank=True)
    invoice_type = models.CharField(
        max_length=10,
        choices=[
            ('388', 'Simplified Invoice'),
            ('381', 'Credit Note'),
            ('383', 'Debit Note'),
        ],
        default='388'
    )
    related_invoice = models.ForeignKey(
        'self',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='related_notes'
    )
    credit_note_reason = models.TextField(blank=True, null=True)

# migration done
class OrderProduct(models.Model):
    product = models.ForeignKey(Product, on_delete=models.SET_NULL, null=True)
    product_name = models.CharField(max_length=100, null=True)
    order = models.ForeignKey(Order, on_delete=models.CASCADE, default=None)
    quantity = models.IntegerField(_("quantity"))
    sale_price = models.DecimalField(_('sale_price'), max_digits=10, decimal_places=2, null=True)
    discount = models.DecimalField(_('discount'), max_digits=10, decimal_places=2, default=0)
    price_after_discount = models.DecimalField(_('price_after_discount'), max_digits=10, decimal_places=2, default=0)

    class Meta:
        db_table = "main_order_product"

# migration done
class OrderService(models.Model):
    service = models.ForeignKey(Service, on_delete=models.SET_NULL, null=True)
    service_name = models.CharField(max_length=100, null=True)
    order = models.ForeignKey(Order, on_delete=models.CASCADE, default=None)
    quantity = models.IntegerField(_("quantity"))
    sale_price = models.DecimalField(_('sale_price'), max_digits=10, decimal_places=2, null=True)
    discount = models.DecimalField(_('discount'), max_digits=10, decimal_places=2, default=0)
    price_after_discount = models.DecimalField(_('price_after_discount'), max_digits=10, decimal_places=2, default=0)
    employee = models.ForeignKey(Employee, on_delete=models.CASCADE, null=True)

    class Meta:
        db_table = "main_order_service"

# migration done
class NormalItem(models.Model):
    name = models.CharField(max_length=100)
    branch = models.ForeignKey(Branch, on_delete=models.SET_NULL, null=True)

# migration done
class NormalExpense(models.Model):
    purchase_date = models.DateField(auto_now=False, auto_now_add=False)
    normal_item = models.ForeignKey(NormalItem, on_delete=models.SET_NULL, null=True)
    cost = models.DecimalField(max_digits=10, decimal_places=2)

# migration done
class ServiceItem(models.Model):
    name = models.CharField(max_length=100)
    branch = models.ForeignKey(Branch, on_delete=models.SET_NULL, null=True)

# migration done
class ServiceExpense(models.Model):
    date = models.DateField(auto_now=False, auto_now_add=False)
    service_item = models.ForeignKey(ServiceItem, on_delete=models.SET_NULL, null=True)
    cost = models.DecimalField(max_digits=10, decimal_places=2)

# migration done
class Fee(models.Model):
    name = models.CharField(max_length=100)
    branch = models.ForeignKey(Branch, on_delete=models.SET_NULL, null=True)

# migration done
class FeeExpense(models.Model):
    date = models.DateField(auto_now=False, auto_now_add=False)
    fee = models.ForeignKey(Fee, on_delete=models.SET_NULL, null=True)
    cost = models.DecimalField(max_digits=10, decimal_places=2)

# migration done
class Asset(models.Model):
    name = models.CharField(max_length=100)
    branch = models.ForeignKey(Branch, on_delete=models.SET_NULL, null=True)

# migration done
class AssetExpense(models.Model):
    date = models.DateField(auto_now=False, auto_now_add=False)
    asset = models.ForeignKey(Asset, on_delete=models.SET_NULL, null=True)
    cost = models.DecimalField(max_digits=10, decimal_places=2)
    quantity = models.IntegerField(null=True, blank=True)

# migration done
# fixed datetime
class Shift(models.Model):
    branch = models.ForeignKey(Branch, on_delete=models.CASCADE)
    start_at = models.DateTimeField(_("start_at"))
    end_at = models.DateTimeField(_("end_at"), null=True, blank=True)
    created_at = models.DateTimeField(_("created_at"), auto_now_add=True)
    updated_at = models.DateTimeField(_("updated_at"), auto_now=True)

# migration done
class CashierCashProgress(models.Model):
    start_cash_amount = models.DecimalField(max_digits=10, decimal_places=2)
    income_amount = models.DecimalField(max_digits=10, decimal_places=2, null=True, default=0)
    feed_amount = models.DecimalField(max_digits=10, decimal_places=2, null=True, default=0)
    purchases_amount = models.DecimalField(max_digits=10, decimal_places=2, null=True, default=0)
    Incidental_purchases_amount = models.DecimalField(max_digits=10, decimal_places=2, null=True, default=0)
    paid_commissions_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    current_cash_amount = models.DecimalField(max_digits=10, decimal_places=2)
    shift = models.ForeignKey(Shift, on_delete=models.SET_NULL, null=True)
    branch = models.ForeignKey(Branch, on_delete=models.SET_NULL, null=True)
    cashier_feed = models.ForeignKey("CashierFeed", on_delete=models.SET_NULL, null=True)
    cashier_deduct = models.ForeignKey("CashierDeduct", on_delete=models.SET_NULL, null=True)
    date = models.DateTimeField(_("date"), null=True, blank=True)

# migration done
class DaysReport(models.Model):
    shift_start_at = models.DateTimeField(_("shift_start_at"))
    shift_end_at = models.DateTimeField(_("shift_end_at"))
    total_invoices = models.IntegerField(_("total_invoices"))
    total_income = models.DecimalField(max_digits=10, decimal_places=2, null=True)
    total_commissions = models.DecimalField(max_digits=10, decimal_places=2, null=True)
    total_purchases = models.DecimalField(max_digits=10, decimal_places=2, null=True)
    total_incidental_purchases = models.DecimalField(max_digits=10, decimal_places=2, null=True)
    branch = models.ForeignKey(Branch, on_delete=models.SET_NULL, null=True)

# migration done
# fixed datetime
class Deduction(models.Model):
    employee = models.ForeignKey(Employee, on_delete=models.SET_NULL, null=True)
    amount = models.DecimalField(max_digits=10, decimal_places=2, null=True)
    reason = models.CharField(max_length=100)
    date = models.DateTimeField(_("date"), auto_now_add=True)
    branch = models.ForeignKey(Branch, on_delete=models.SET_NULL, null=True)

# migration done
# fixed datetime
class Advance(models.Model):
    employee = models.ForeignKey(Employee, on_delete=models.SET_NULL, null=True)
    amount = models.DecimalField(max_digits=10, decimal_places=2, null=True)
    statement = models.CharField(max_length=100)
    date = models.DateTimeField(_("date"), auto_now_add=True)
    branch = models.ForeignKey(Branch, on_delete=models.SET_NULL, null=True)

# migration done
class EmployeeCredit(models.Model):
    employee = models.ForeignKey(Employee, on_delete=models.SET_NULL, null=True)
    date = models.DateTimeField(_("date"))
    item = models.CharField(max_length=100, null=True)
    advances_and_deductions = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    current_credit = models.DecimalField(max_digits=10, decimal_places=2, null=True)
    creditor = models.DecimalField(max_digits=10, decimal_places=2, null=True)
    debitor = models.DecimalField(max_digits=10, decimal_places=2, null=True)
    final_credit = models.DecimalField(max_digits=10, decimal_places=2, null=True)
    branch = models.ForeignKey(Branch, on_delete=models.SET_NULL, null=True)
    deduction = models.ForeignKey(Deduction, on_delete=models.CASCADE, null=True)
    advance = models.ForeignKey(Advance, on_delete=models.CASCADE, null=True)
    shift = models.ForeignKey(Shift, on_delete=models.SET_NULL, null=True)
    commission_reckoning = models.ForeignKey("CommissionReckoning", on_delete=models.SET_NULL, null=True)
    reckoning = models.ForeignKey("Reckoning", on_delete=models.SET_NULL, null=True)

# migration done
class BranchCreditProgress(models.Model):
    date = models.DateTimeField(_("date"), null=True)
    start_credit_amount = models.DecimalField(max_digits=10, decimal_places=2, null=True)
    credit_payment_total = models.DecimalField(max_digits=10, decimal_places=2, null=True, default=0)
    cash_payment_total = models.DecimalField(max_digits=10, decimal_places=2, null=True, default=0)
    total_income = models.DecimalField(max_digits=10, decimal_places=2, null=True, default=0)
    total_commissions = models.DecimalField(max_digits=10, decimal_places=2, null=True, default=0)
    total_paid_commissions = models.DecimalField(max_digits=10, decimal_places=2, null=True, default=0)
    total_remaining_commissions = models.DecimalField(max_digits=10, decimal_places=2, null=True, default=0)
    total_purchases_amount = models.DecimalField(max_digits=10, decimal_places=2, null=True, default=0)
    total_incidental_purchases_amount = models.DecimalField(max_digits=10, decimal_places=2, null=True, default=0)
    credit = models.DecimalField(max_digits=10, decimal_places=2, null=True, default=0)
    total_deductions = models.DecimalField(max_digits=10, decimal_places=2, null=True, default=0)
    total_cash_feed = models.DecimalField(max_digits=10, decimal_places=2, null=True, default=0)
    final_credit = models.DecimalField(max_digits=10, decimal_places=2, null=True)
    shift = models.ForeignKey(Shift, on_delete=models.SET_NULL, null=True)
    cashier_feed = models.ForeignKey("CashierFeed", on_delete=models.SET_NULL, null=True)
    cashier_deduct = models.ForeignKey("CashierDeduct", on_delete=models.SET_NULL, null=True)
    branch = models.ForeignKey(Branch, on_delete=models.SET_NULL, null=True)

# migration done
# fixed datetime
class Reckoning(models.Model):
    total_dues = models.DecimalField(max_digits=10, decimal_places=2, null=True)
    total_deductions = models.DecimalField(max_digits=10, decimal_places=2, null=True)
    total_remainings = models.DecimalField(max_digits=10, decimal_places=2, null=True)
    date_from = models.DateTimeField(_("date_from"))
    date_to = models.DateTimeField(_("date_to"))
    date = models.DateTimeField(_("date"),auto_now_add=True)
    branch = models.ForeignKey(Branch, on_delete=models.SET_NULL, null=True)
    cashier_amount_result = models.DecimalField(max_digits=10, decimal_places=2, null=True)
    cashier_cash_progress = models.ForeignKey(CashierCashProgress, on_delete=models.SET_NULL, null=True)
    branch_credit_progress = models.ForeignKey(BranchCreditProgress, on_delete=models.SET_NULL, null=True)

# migration done
class ReckoningDetail(models.Model):
    reckoning = models.ForeignKey(Reckoning, on_delete=models.CASCADE, null=True)
    employee = models.ForeignKey(Employee, on_delete=models.SET_NULL, null=True)
    commission = models.ForeignKey(Commission, on_delete=models.SET_NULL, null=True)
    remaining_dues = models.DecimalField(max_digits=10, decimal_places=2, null=True)
    deducted_amount = models.DecimalField(max_digits=10, decimal_places=2, null=True)
    statement = models.CharField(max_length=100, null=True)

# migration done
# fixed datetime
class CommissionReckoning(models.Model):
    total_dues = models.DecimalField(max_digits=10, decimal_places=2, null=True)
    total_paid = models.DecimalField(max_digits=10, decimal_places=2, null=True)
    total_remainings = models.DecimalField(max_digits=10, decimal_places=2, null=True)
    date_from = models.DateTimeField(_("date_from"), null=True)
    date_to = models.DateTimeField(_("date_to"), null=True)
    date = models.DateTimeField(_("date"),auto_now_add=True, null=True)
    branch = models.ForeignKey(Branch, on_delete=models.SET_NULL, null=True)
    cashier_cash_progress = models.ForeignKey(CashierCashProgress, on_delete=models.SET_NULL, null=True)
    employee_credit = models.ForeignKey(EmployeeCredit, on_delete=models.SET_NULL, null=True)

# migration done
class CommissionReckoningDetail(models.Model):
    commission_reckoning = models.ForeignKey(CommissionReckoning, on_delete=models.CASCADE, null=True)
    employee = models.ForeignKey(Employee, on_delete=models.SET_NULL, null=True)
    commission = models.ForeignKey(Commission, on_delete=models.SET_NULL, null=True)
    remaining_dues = models.DecimalField(max_digits=10, decimal_places=2, null=True)
    paid_amount = models.DecimalField(max_digits=10, decimal_places=2, null=True)

# migration done
# fixed datetime
class EmpSalary(models.Model):
    PAID = 'paid'
    UNPAID = 'unpaid'
    SALARY_STATUS = [(PAID, _('paid')), (UNPAID, _('unpaid'))]

    employee = models.ForeignKey(Employee, on_delete=models.SET_NULL, null=True)
    amount = models.DecimalField(max_digits=10, decimal_places=2, null=True)
    branch = models.ForeignKey(Branch, on_delete=models.SET_NULL, null=True)
    date = models.DateTimeField(_("date"), auto_now_add=True, null=True)
    status = models.CharField(_('status'), max_length=100, choices=SALARY_STATUS, default=UNPAID)

# migration done
# fixed datetime
class SalaryReckoning(models.Model):
    empsalary = models.ForeignKey(EmpSalary, on_delete=models.SET_NULL, null=True)
    deduction_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    remaining_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    statement = models.CharField(max_length=100, null=True)
    branch = models.ForeignKey(Branch, on_delete=models.SET_NULL, null=True)
    date = models.DateTimeField(_("date"), auto_now_add=True, null=True)
    employee = models.ForeignKey(Employee, on_delete=models.SET_NULL, null=True)

# migration done
class ServiceProvider(models.Model):
    name = models.CharField(_('name'), max_length=50)
    tax_status = models.BooleanField(_('tax_status'), default=False)
    tax_number = models.CharField(_('tax_number'), max_length=15, null=True, blank=True)

    def __str__(self):
        return self.name

# migration done
class GeneralExpensesItem(models.Model):
    name = models.CharField(_('name'), max_length=50)
    tax_status = models.BooleanField(_('tax_status'), default=False)
    branch = models.ForeignKey(Branch, on_delete=models.SET_NULL, null=True)

    def __str__(self):
        return self.name

# migration done
# fixed datetime
class GeneralExpense(models.Model):
    item = models.ForeignKey(GeneralExpensesItem, on_delete=models.SET_NULL, null=True)
    item_name = models.CharField(_('item name'), max_length=50)
    item_price = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    service_provider = models.ForeignKey(ServiceProvider, on_delete=models.SET_NULL, null=True)
    total_ex_vat = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    vat_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    total = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    branch = models.ForeignKey(Branch, on_delete=models.SET_NULL, null=True)
    date_created = models.DateTimeField(_("date"), auto_now_add=True, null=True)

# migration done
# fixed datetime
class CashierFeed(models.Model):
    amount = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    statement = models.CharField(_('item name'), max_length=150, null=True)
    cashier_start_credit = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    cashier_final_credit = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    branch = models.ForeignKey(Branch, on_delete=models.SET_NULL, null=True)
    date_created = models.DateTimeField(_("date"), auto_now_add=True, null=True)

# migration done
# fixed datetime
class CashierDeduct(models.Model):
    amount = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    statement = models.CharField(_('item name'), max_length=150, null=True)
    cashier_start_credit = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    cashier_final_credit = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    branch = models.ForeignKey(Branch, on_delete=models.SET_NULL, null=True)
    date_created = models.DateTimeField(_("date"), auto_now_add=True, null=True)

# migration done
# fixed datetime
class EmployeeReckoning(models.Model):
    employee = models.ForeignKey(Employee, on_delete=models.SET_NULL, null=True)
    user_id = models.IntegerField(null=True, blank=True)
    total_creditor = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    total_debitor = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    final_credit = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    branch = models.ForeignKey(Branch, on_delete=models.SET_NULL, null=True)
    date_created = models.DateTimeField(_("date"), auto_now_add=True, null=True)
