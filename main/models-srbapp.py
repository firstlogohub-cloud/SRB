from django.db import models
from members.models import CustomUser
from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.utils.translation import ugettext_lazy as _
from django.db.models import Func


#---------------------------------------------------------Image Model--------------------------------------------------------------------
class Image(models.Model):
    image = models.ImageField(_('image'),upload_to="services", height_field=None, width_field=None, max_length=None)
# --------------------------------------------------------Salon Model--------------------------------------------------------------------
class Salon(models.Model):
    name = models.CharField(max_length=150)
    tax_status = models.BooleanField(default=False)
    tax_number = models.CharField(max_length=15,null=True)
    phone = models.CharField(max_length=10)
    logo = models.ImageField(_('image'),upload_to="logos",blank=True,null=True,default=None)
    demo = models.BooleanField(_('demo'),default=False)

    def __str__(self):
        return self.name
# --------------------------------------------------------Branch Model--------------------------------------------------------------------
class Branch(models.Model):
    class Meta:
        verbose_name_plural = "branches"
    name = models.CharField(max_length=150)
    location = models.CharField(max_length=255)
    salon = models.ForeignKey("Salon",on_delete=models.SET_NULL, null=True)
    
    def __str__(self):
        return self.name
# --------------------------------------------------------Customer Model--------------------------------------------------------------------
class Customer(models.Model):
    name = models.CharField(_('name'),max_length=50,null=True,blank=True)
    phone = models.CharField(_('phone'),max_length=10)
    salon = models.ForeignKey("main.Salon", on_delete=models.SET_NULL, null=True)
    branch = models.ForeignKey("main.Branch",verbose_name=_('branch'), on_delete=models.SET_NULL, null=True)

    def __str__(self):
        return self.name
# --------------------------------------------------------------Product Model--------------------------------------------------------------
class Product(models.Model):
    CARTON = 'carton'
    UNIT = 'unit'

    UNIT_TYPE = [
       (CARTON, _('carton')),
       (UNIT, _('unit')),
    ]
    name = models.CharField(_('Name'),max_length=50)
    image = models.ImageField(_('image'),upload_to="products", height_field=None, width_field=None, max_length=None)
    unit_type = models.CharField(_('unit_type'),max_length=100, choices=UNIT_TYPE,default=UNIT)
    carton_items_count = models.PositiveIntegerField(_("carton_items_count"),default=1)
    sale_price = models.DecimalField(_('sale_price'),max_digits=10, decimal_places=2)
    salon = models.ForeignKey("main.Salon",verbose_name="salon", on_delete=models.SET_NULL, null=True)
    branch = models.ForeignKey("main.Branch",verbose_name=_('branch') ,on_delete=models.SET_NULL, null=True)

    def __str__(self):
        return self.name
# ------------------------------------------------------------Service Model----------------------------------------------------------------
class Service(models.Model):
    # BEARD_SHAVE = 'beard shave'
    # BEARD_FIX = 'beard fix'
    # HAIR_SHAVE = 'hair shave'
    # BEARD_DYE = 'beard dye'
    # HAIR_DYE = 'hair dye'
    # HAIR_WASH = 'hair wash'
    # NOSE_PATCH = 'nose patch'
    # HAIR_DRYER = 'hair dryer'
    # OIL_BATH = 'oil bath'
    # STRAIGHTENER = 'straightener'
    # FACIAL_HAIR_REMOVAL_WITH_WICK = 'facial hair removal with wick'
    # FACIAL_HAIR_REMOVAL_WITH_WAX = 'facial hair removal with wax'
    # EARS_NOSE_HAIR_REMOVAL_WITH_WAX = 'ears and nose hair removal with wax'
    # FACE_EARS_NOSE_HAIR_REMOVAL_WITH_WAX = 'face ears and nose hair removal with wax'
    # CLEANING_AND_CUTTING_TOENAILS = 'cleaning and cutting toenails'
    # CLEANING_AND_CUTTING_FINGERNAILS = 'cleaning and cutting fingernails'
    # CLEANING_AND_CUTTING_NAILS = 'cleaning and cutting nails'
    # NORMAL_FACE_SKIN_CLEANING = 'normal face skin cleaning'
    # FULL_FACE_SKIN_CLEANING = 'full face skin cleaning'
    # VIP_SKIN_CLEANING = 'VIP skin cleaning'

    # SHORT_HAIR_PROTEIN = 'short hair protein'
    # MEDIUM_HAIR_PROTEIN = 'medium hair protein'
    # LONG_HAIR_PROTEIN = 'long hair protein'

    # SHORT_HAIR_CREATINE = 'short hair creatine'
    # MEDIUM_HAIR_CREATINE = 'medium hair creatine'
    # LONG_HAIR_CREATINE = 'long hair creatine'

    # CHARCOAL_MASK = 'charcoal mask'
    # BABY_HAIR_CUT = 'baby hair cut'

    # SERVICES = [
    #    (BEARD_SHAVE, _('beard shave')),
    #    (BEARD_FIX, _('beard fix')),
    #    (HAIR_SHAVE, _('hair shave')),
    #    (BEARD_DYE, _('beard dye')),
    #    (HAIR_DYE, _('hair dye')),
    #    (HAIR_WASH, _('hair wash')),
    #    (NOSE_PATCH, _('nose patch')),
    #    (HAIR_DRYER, _('hair dryer')),
    #    (OIL_BATH, _('oil bath')),
    #    (STRAIGHTENER, _('straightener')),
    #    (FACIAL_HAIR_REMOVAL_WITH_WICK, _('facial hair removal with wick')),
    #    (FACIAL_HAIR_REMOVAL_WITH_WAX, _('facial hair removal with wax')),
    #    (EARS_NOSE_HAIR_REMOVAL_WITH_WAX, _('ears and nose hair removal with wax')),
    #    (FACE_EARS_NOSE_HAIR_REMOVAL_WITH_WAX, _('face ears and nose hair removal with wax')),
    #    (CLEANING_AND_CUTTING_TOENAILS, _('cleaning and cutting toenails')),
    #    (CLEANING_AND_CUTTING_FINGERNAILS, _('cleaning and cutting fingernails')),
    #    (CLEANING_AND_CUTTING_NAILS, _('cleaning and cutting nails')),
    #    (NORMAL_FACE_SKIN_CLEANING, _('normal face skin cleaning')),
    #    (FULL_FACE_SKIN_CLEANING, _('full face skin cleaning')),
    #    (VIP_SKIN_CLEANING, _('VIP skin cleaning')),

    #    (SHORT_HAIR_PROTEIN, _('short hair protein')),
    #    (MEDIUM_HAIR_PROTEIN, _('medium hair protein')),
    #    (LONG_HAIR_PROTEIN, _('long hair protein')),
    #    (SHORT_HAIR_CREATINE, _('short hair creatine')),
    #    (MEDIUM_HAIR_CREATINE, _('medium hair creatine')),
    #    (LONG_HAIR_CREATINE, _('long hair creatine')),
    #    (CHARCOAL_MASK, _('charcoal mask')),
    #    (BABY_HAIR_CUT, _('baby hair cut')),
    # ]
    name = models.CharField(_('name'),max_length=100)
    image = models.ForeignKey("main.Image", on_delete=models.SET_NULL, null=True)
    price = models.DecimalField(max_digits=10, decimal_places=2)
    salon = models.ForeignKey("main.Salon", on_delete=models.SET_NULL, null=True)
    branch = models.ForeignKey("main.Branch", on_delete=models.SET_NULL, null=True)

    def __str__(self):
        return self.name
# -------------------------------------------------------------Provider Model---------------------------------------------------------------
class Provider(models.Model):
    name = models.CharField(_('name'),max_length=50)
    phone = models.CharField(_('phone'),max_length=10)
    tax_number = models.BigIntegerField(_("tax_number"),default=0,max_length=10)
    salon = models.ForeignKey("main.Salon",verbose_name=_('salon'), on_delete=models.SET_NULL, null=True)

    def __str__(self):
        return self.name
#--------------------------------------------------------------incidental Product Model-------------------------------------------------
class IncidentalProduct(models.Model):
    name = models.CharField(_('Name'),max_length=50)
    sale_price = models.DecimalField(_('sale_price'),max_digits=10, decimal_places=2,default=1)
    salon = models.ForeignKey("main.Salon",verbose_name="salon", on_delete=models.SET_NULL, null=True)
    branch = models.ForeignKey("main.Branch",verbose_name=_('branch') ,on_delete=models.SET_NULL, null=True)

    def __str__(self):
        return self.name
#--------------------------------------------------------------incidental Purchase Model-------------------------------------------------
class IncidentalPurchase(models.Model):
    WITH_VAT = 'with vat'
    WITHOUT_VAT = 'without vat'
    VAT_STATUS = [
       (WITH_VAT, _('with vat')),
       (WITHOUT_VAT, _('without vat')),
    ]
    provider = models.ForeignKey("Provider",verbose_name=_('provider'), on_delete=models.SET_NULL,null=True)
    user = models.ForeignKey(settings.AUTH_USER_MODEL,verbose_name=_('user'), on_delete=models.SET_NULL,null=True)
    date_created = models.DateTimeField(_('date_created'),auto_now=True, null=True)
    vat_status = models.CharField(_("vat status"), max_length=50, choices=VAT_STATUS,default=WITHOUT_VAT)
    vat_amount = models.DecimalField(_('vat'),max_digits=10, decimal_places=2,default=0)
    total_ex_vat = models.DecimalField(_('total'),max_digits=10, decimal_places=2,default=0)
    total = models.DecimalField(_('total'),max_digits=10, decimal_places=2,default=0)
    product = models.ManyToManyField("IncidentalProduct",verbose_name=_('products'), through="IncidentalPurchaseProduct")
    discount = models.DecimalField(_('discount_amount'),max_digits=10, decimal_places=2, blank=True,default=0)
    salon = models.ForeignKey("main.Salon",verbose_name=_('salon'), on_delete=models.SET_NULL, null=True)
    branch = models.ForeignKey("main.Branch",verbose_name=_('branch'), on_delete=models.SET_NULL, null=True)
    shift = models.ForeignKey("Shift",verbose_name=_('shift'), on_delete=models.SET_NULL,null=True)
#--------------------------------------------------------------incidental PurchaseProdect pivot Model-------------------------------------------------
class IncidentalPurchaseProduct(models.Model):
    product = models.ForeignKey("IncidentalProduct", on_delete=models.SET_NULL,null=True)
    product_name = models.CharField(max_length=100,null=True)
    incidental_purchase = models.ForeignKey("IncidentalPurchase", on_delete=models.CASCADE,default=None)
    quantity = models.IntegerField(_("quantity"))
    price = models.DecimalField(_('price'),max_digits=10, decimal_places=2,null=True)

    class Meta:
        db_table = "main_incidental_purchase_product"


# ---------------------------------------------------------------Purcahse Model-------------------------------------------------------------
class Purchase(models.Model):
    WITH_VAT = 'with vat'
    WITHOUT_VAT = 'without vat'
    VAT_STATUS = [
       (WITH_VAT, _('with vat')),
       (WITHOUT_VAT, _('without vat')),
    ]
    provider = models.ForeignKey("Provider",verbose_name=_('provider'), on_delete=models.SET_NULL,null=True)
    user = models.ForeignKey(settings.AUTH_USER_MODEL,verbose_name=_('user'), on_delete=models.SET_NULL,null=True)
    date_created = models.DateTimeField(_('date_created'),auto_now_add=True,auto_now=False, null=True)
    vat_status = models.CharField(_("vat status"), max_length=50, choices=VAT_STATUS,default=WITHOUT_VAT)
    vat_amount = models.DecimalField(_('vat'),max_digits=10, decimal_places=2,default=0)
    total_ex_vat = models.DecimalField(_('total'),max_digits=10, decimal_places=2,default=0)
    total = models.DecimalField(_('total'),max_digits=10, decimal_places=2,default=0)
    product = models.ManyToManyField("Product",verbose_name=_('products'), through="PurchaseProduct")
    discount = models.DecimalField(_('discount_amount'),max_digits=10, decimal_places=2, blank=True,default=0)
    salon = models.ForeignKey("main.Salon",verbose_name=_('salon'), on_delete=models.SET_NULL, null=True)
    branch = models.ForeignKey("main.Branch",verbose_name=_('branch'), on_delete=models.SET_NULL, null=True)
    shift = models.ForeignKey("Shift",verbose_name=_('shift'), on_delete=models.SET_NULL,null=True)
#--------------------------------------------------------------purchase product pivot table custom----------------------------------------------
class PurchaseProduct(models.Model):
    product = models.ForeignKey("Product", on_delete=models.SET_NULL,null=True)
    product_name = models.CharField(max_length=100,null=True)
    purchase = models.ForeignKey("Purchase", on_delete=models.CASCADE,default=None)
    quantity = models.IntegerField(_("quantity"))
    price = models.DecimalField(_('price'),max_digits=10, decimal_places=2,null=True)

    class Meta:
        db_table = "main_purchase_product"

# --------------------------------------------------------------------Employee Model--------------------------------------------------------
class Employee(models.Model):
    COMMISSION_ONLY = 'only commission'
    SALARY_ONLY = 'only salary'
    SALARY_COMMISSION = 'salary and commission'
    DEAL_TYPE = [
       (COMMISSION_ONLY, _('only commission')),
       (SALARY_ONLY, _('only salary')),
       (SALARY_COMMISSION, _('salary and commission')),
    ]
    # DAILY_TARGET = 'daily target based commission'
    # MONTHLY_TARGET = 'monthly target based commission'
    FIXED_COMMISSION = 'fixed commission'
    COMMISSION_TYPE = [
    #    (DAILY_TARGET, _('daily target based commission')),
    #    (MONTHLY_TARGET, _('monthly target based commission')),
       (FIXED_COMMISSION, _('fixed commission')),
    ]
    EMPLOYEE_RESPONSIBLE = 'Employee will pay for id, heath card and insurance costs'
    SALON_RESPONSIBLE = 'Salon will pay for id, heath card and insurance costs'

    COST_RESPONSIBLE = [
       (EMPLOYEE_RESPONSIBLE, _('Employee will pay for id, heath card and insurance costs')),
       (SALON_RESPONSIBLE, _('Salon will pay for id, heath card and insurance costs')),
    ]
    
    BARBER = 'barber'
    MASSAGE = 'massage specialist'
    BODYCARE = 'bodycare and manicare'
    LABOR = 'labor'
    POSITION = [
       (BARBER, _('barber')),
       (MASSAGE, _('massage specialist')),
       (BODYCARE, _('bodycare and manicare')),
       (LABOR, _('labor')),
    ]

    ACTIVE = 'active'
    INACTIVE = 'inactive'
    STATUS = [
       (ACTIVE, _('active')),
       (INACTIVE, _('inactive')),
    ]

    name = models.CharField(_('Name'),max_length=100)
    id_number = models.CharField(_('id_number'),max_length=10)
    id_expiration = models.DateField(_('id_expiration'),auto_now=False, auto_now_add=False)
    health_card = models.CharField(_('health_card'),max_length=10)
    health_card_expiration = models.DateField(_('health_card_expiration_date'),auto_now=False, auto_now_add=False)
    position = models.CharField(_('position'),max_length=100, choices=POSITION, default=BARBER)
    deal_type = models.CharField(_('deal_type'),max_length=50, choices=DEAL_TYPE, default=SALARY_ONLY)
    # commission = models.IntegerField(_('commission'),validators=[MinValueValidator(0), MaxValueValidator(100)], null=True, blank=True)
    salary = models.DecimalField(_('salary'),max_digits=10, decimal_places=2, null=True, blank=True)
    commission_type = models.CharField(_('extra_commission_type'),max_length=50, choices=COMMISSION_TYPE,null=True,blank=True)
    fixed_commission = models.IntegerField(_('fixed_commission'),validators=[MinValueValidator(0), MaxValueValidator(100)], null=True, blank=True)
    daily_commission = models.IntegerField(_('daily_commission'),validators=[MinValueValidator(0), MaxValueValidator(100)], null=True, blank=True)
    monthly_commission = models.IntegerField(_('monthly_commission'),validators=[MinValueValidator(0), MaxValueValidator(100)], null=True, blank=True)
    daily_target = models.DecimalField(_('daily_target'),max_digits=10, decimal_places=2, null=True, blank=True)
    monthly_target = models.DecimalField(_('monthly_target'),max_digits=10, decimal_places=2, null=True, blank=True)
    product_sale_commission = models.IntegerField(_('product_sale_commission'),validators=[MinValueValidator(0), MaxValueValidator(100)], null=True, blank=True)
    total_income_target = models.DecimalField(_('total_income_target'),max_digits=10, decimal_places=2, null=True, blank=True)
    total_income_commission = models.IntegerField(_('total_income_commission'),validators=[MinValueValidator(0), MaxValueValidator(100)], null=True, blank=True)
    id_cost = models.DecimalField(_('id_cost'),max_digits=10, decimal_places=2)
    health_card_cost = models.DecimalField(_('health_card_cost'),max_digits=10, decimal_places=2)
    insurance_cost = models.DecimalField(_('insurance_cost'),max_digits=10, decimal_places=2)
    cost_responsible = models.CharField(_('cost_responsible'),max_length=300, choices=COST_RESPONSIBLE, default=SALON_RESPONSIBLE)
    salon = models.ForeignKey("main.Salon",verbose_name=_('salon'), on_delete=models.SET_NULL, null=True)
    branch = models.ForeignKey("main.Branch",verbose_name=_('branch'), on_delete=models.SET_NULL, null=True)
    join_date = models.DateTimeField(auto_now=False,auto_now_add=True,null=True)
    status = models.CharField(_('status'),max_length=300, choices=STATUS, default=ACTIVE)

    def __str__(self):
        return self.name
# -------------------------------------------------------------Comission Model---------------------------------------------------------------
class Commission(models.Model):
    employee = models.ForeignKey("Employee",related_name="employee_id", on_delete=models.SET_NULL,null=True)
    commission_amount = models.DecimalField(max_digits=10, decimal_places=4)
    paid_amount = models.DecimalField(max_digits=10, decimal_places=4)
    remaining = models.DecimalField(max_digits=10, decimal_places=4)
    date = models.DateTimeField(auto_now=False,auto_now_add=True)
    order = models.ForeignKey("main.Order",verbose_name="order", on_delete=models.CASCADE, null=True)
    branch = models.ForeignKey("main.Branch",verbose_name="branch", on_delete=models.SET_NULL, null=True)
    shift = models.ForeignKey("main.Shift",verbose_name="shift", on_delete=models.SET_NULL, null=True)
# -------------------------------------------------------------Archive Comission Model---------------------------------------------------------------
class CommissionArchive(models.Model):
    employee = models.ForeignKey("Employee", on_delete=models.SET_NULL,null=True)
    commission_amount = models.DecimalField(max_digits=10, decimal_places=4)
    paid_amount = models.DecimalField(max_digits=10, decimal_places=4)
    remaining = models.DecimalField(max_digits=10, decimal_places=4)
    date = models.DateTimeField(auto_now=False,auto_now_add=True)
    order = models.ForeignKey("main.Order",verbose_name="order", on_delete=models.CASCADE, null=True)
    branch = models.ForeignKey("main.Branch",verbose_name="branch", on_delete=models.SET_NULL, null=True)
    shift = models.ForeignKey("main.Shift",verbose_name="shift", on_delete=models.SET_NULL, null=True)
    commission = models.ForeignKey("main.Commission",verbose_name="commission", on_delete=models.SET_NULL, null=True)
# --------------------------------------------------------------------Order Model--------------------------------------------------------
class Order(models.Model):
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
    PAYMENT_METHOD = [
       (CASH, 'cash payment'),
       (ONLINE, 'online payment'),
    ]
    customer = models.ForeignKey("Customer",verbose_name=_('customer'), on_delete=models.SET_NULL,null=True)
    user = models.ForeignKey(settings.AUTH_USER_MODEL,verbose_name=_('user'), on_delete=models.SET_NULL,null=True)
    employee = models.ForeignKey("Employee",verbose_name=_('employee'), on_delete=models.SET_NULL,null=True)
    date_created = models.DateTimeField(_('date_created'),auto_now=False,auto_now_add=True, null=True)
    vat_amount = models.DecimalField(_('vat'),max_digits=10, decimal_places=2,default=0)
    total_ex_vat = models.DecimalField(_('total'),max_digits=10, decimal_places=2,default=0)
    total = models.DecimalField(_('total'),max_digits=10, decimal_places=2,default=0)
    payment_method = models.CharField(_('payment_method'),max_length=50, choices=PAYMENT_METHOD)
    product = models.ManyToManyField("Product",verbose_name=_('products'), through="OrderProduct")
    service = models.ManyToManyField("Service",verbose_name=_('services'), through="OrderService")
    discount = models.DecimalField(_('discount_amount'),max_digits=10, decimal_places=2, blank=True,default=0)
    tips = models.DecimalField(_('tips'),max_digits=10, decimal_places=2, blank=True,default=0)
    tips_payment_method = models.CharField(_('tips_payment_method'),max_length=50, choices=PAYMENT_METHOD,null=True,blank=True)
    salon = models.ForeignKey("main.Salon",verbose_name=_('salon'), on_delete=models.SET_NULL, null=True)
    branch = models.ForeignKey("main.Branch",verbose_name=_('branch'), on_delete=models.SET_NULL, null=True)
    invoice_no = models.CharField(max_length=500, default=increment_invoice_number, null=True, blank=True)
    employee_commission = models.DecimalField(_('commission'),max_digits=10, decimal_places=2,default=0)
    shift = models.ForeignKey("Shift",verbose_name=_('shift'), on_delete=models.SET_NULL,null=True)
    receipt = models.FileField(upload_to='receipts', null=True, blank=True)
    profit = models.DecimalField(_('profit'),max_digits=10, decimal_places=2,default=0)
    # branch = models.ForeignKey("main.Branch",verbose_name=_('branch'), on_delete=models.SET_NULL, null=True)


#--------------------------------------------------------------order product pivot table custom----------------------------------------------
class OrderProduct(models.Model):
    product = models.ForeignKey("Product", on_delete=models.SET_NULL,null=True)
    product_name = models.CharField(max_length=100,null=True)
    order = models.ForeignKey("Order", on_delete=models.CASCADE,default=None)
    quantity = models.IntegerField(_("quantity"))
    sale_price = models.DecimalField(_('sale_price'),max_digits=10, decimal_places=2,null=True)

    class Meta:
        db_table = "main_order_product"
#--------------------------------------------------------------order service pivot table custom----------------------------------------------
class OrderService(models.Model):
    service = models.ForeignKey("Service", on_delete=models.SET_NULL,null=True)
    service_name = models.CharField(max_length=100,null=True)
    order = models.ForeignKey("Order", on_delete=models.CASCADE,default=None)
    quantity = models.IntegerField(_("quantity"))
    sale_price = models.DecimalField(_('sale_price'),max_digits=10, decimal_places=2,null=True)
    employee = models.ForeignKey("Employee", on_delete=models.CASCADE,null=True)

    class Meta:
        db_table = "main_order_service"
# ---------------------------------------------------------------------NomalItem Model-------------------------------------------------------
class NormalItem(models.Model):
    name = models.CharField(max_length=100)
    salon = models.ForeignKey("main.Salon", on_delete=models.SET_NULL, null=True)
    branch = models.ForeignKey("main.Branch", on_delete=models.SET_NULL, null=True)
# ---------------------------------------------------------------------NormalExpense Model-------------------------------------------------------
class NormalExpense(models.Model):
    purchase_date = models.DateField(auto_now=False, auto_now_add=False)
    normal_item = models.ForeignKey("NormalItem", on_delete=models.SET_NULL,null=True)
    cost = models.DecimalField(max_digits=5, decimal_places=2)
    
# ------------------------------------------------------------------------ServiceItem Model----------------------------------------------------
class ServiceItem(models.Model):
    name = models.CharField(max_length=100)
    salon = models.ForeignKey("main.Salon", on_delete=models.SET_NULL, null=True)
    branch = models.ForeignKey("main.Branch", on_delete=models.SET_NULL, null=True)
# -----------------------------------------------------------------------ServiceExpense Model-----------------------------------------------------
class ServiceExpense(models.Model):
    date = models.DateField(auto_now=False, auto_now_add=False)
    service_item = models.ForeignKey("ServiceItem", on_delete=models.SET_NULL,null=True)
    cost = models.DecimalField(max_digits=5, decimal_places=2)
# ---------------------------------------------------------------------Fee Model-------------------------------------------------------
class Fee(models.Model):
    name = models.CharField(max_length=100)
    salon = models.ForeignKey("main.Salon", on_delete=models.SET_NULL, null=True)
    branch = models.ForeignKey("main.Branch", on_delete=models.SET_NULL, null=True)
# ----------------------------------------------------------------------FeeExpense Model------------------------------------------------------
class FeeExpense(models.Model):
    date = models.DateField(auto_now=False, auto_now_add=False)
    fee = models.ForeignKey("Fee", on_delete=models.SET_NULL,null=True)
    cost = models.DecimalField(max_digits=10, decimal_places=2)
# ---------------------------------------------------------------------Asset Model-------------------------------------------------------
class Asset(models.Model):
    name = models.CharField(max_length=100)
    salon = models.ForeignKey("main.Salon", on_delete=models.SET_NULL, null=True)
    branch = models.ForeignKey("main.Branch", on_delete=models.SET_NULL, null=True)
# --------------------------------------------------------------------AssetExpense Model--------------------------------------------------------
class AssetExpense(models.Model):
    date = models.DateField(auto_now=False, auto_now_add=False)
    asset = models.ForeignKey("Asset", on_delete=models.SET_NULL,null=True)
    cost = models.DecimalField(max_digits=10, decimal_places=2)
    quantity = models.IntegerField()
# ------------------------------------------------------------Shift Model----------------------------------------------------------------
class Shift(models.Model):
    branch=models.ForeignKey("Branch", on_delete=models.CASCADE)
    start_at = models.DateTimeField(_("start_at"))
    end_at = models.DateTimeField(_("end_at"), null=True)
    created_at = models.DateTimeField(_("created_at"),auto_now_add=True)
    updated_at = models.DateTimeField(_("updated_at"),auto_now=True)
# ------------------------------------------------------------cashier cash progress model----------------------------------------------------------------
class CashierCashProgress(models.Model):
    start_cash_amount = models.DecimalField(max_digits=10, decimal_places=2)
    income_amount = models.DecimalField(max_digits=10, decimal_places=2,null=True,default=0)
    feed_amount = models.DecimalField(max_digits=10, decimal_places=2,null=True,default=0)
    purchases_amount = models.DecimalField(max_digits=10, decimal_places=2,null=True,default=0)
    Incidental_purchases_amount = models.DecimalField(max_digits=10, decimal_places=2,null=True,default=0)
    paid_commissions_amount = models.DecimalField(max_digits=10, decimal_places=2,default=0)
    current_cash_amount = models.DecimalField(max_digits=10, decimal_places=2)
    shift = models.ForeignKey("Shift", on_delete=models.SET_NULL,null=True)
    branch = models.ForeignKey("Branch", on_delete=models.SET_NULL,null=True)
    cashier_feed = models.ForeignKey("CashierFeed", on_delete=models.SET_NULL,null=True)
    # shift_start = models.DateTimeField(auto_now=False,auto_now_add=False,null=True)
    # shift_end = models.DateTimeField(auto_now=False,auto_now_add=False,null=True)
    date   = models.DateTimeField(_("date"),auto_now_add=True, auto_now=False,null=True)

class DaysReport(models.Model):
    shift_start_at = models.DateTimeField(_("shift_start_at"))
    shift_end_at = models.DateTimeField(_("shift_end_at"))
    total_invoices = models.IntegerField(_("total_invoices"))
    total_income = models.DecimalField(max_digits=10, decimal_places=2,null=True)
    total_commissions = models.DecimalField(max_digits=10, decimal_places=2,null=True)
    total_purchases = models.DecimalField(max_digits=10, decimal_places=2,null=True)
    total_incidental_purchases = models.DecimalField(max_digits=10, decimal_places=2,null=True)
    branch = models.ForeignKey("Branch", on_delete=models.SET_NULL,null=True)


class Deduction(models.Model):
    employee = models.ForeignKey("Employee", on_delete=models.SET_NULL,null=True)
    amount = models.DecimalField(max_digits=10, decimal_places=2,null=True)
    reason = models.CharField(max_length=100)
    date   = models.DateTimeField(_("date"),auto_now_add=True, auto_now=False)
    branch = models.ForeignKey("Branch", on_delete=models.SET_NULL,null=True)


class Advance(models.Model):
    employee = models.ForeignKey("Employee", on_delete=models.SET_NULL,null=True)
    amount = models.DecimalField(max_digits=10, decimal_places=2,null=True)
    statement = models.CharField(max_length=100)
    date   = models.DateTimeField(_("date"),auto_now_add=True, auto_now=False)
    branch = models.ForeignKey("Branch", on_delete=models.SET_NULL,null=True)

class EmployeeCredit(models.Model):
    employee = models.ForeignKey("Employee", on_delete=models.SET_NULL,null=True)
    date   = models.DateTimeField(_("date"),auto_now_add=True, auto_now=False)
    item   = models.CharField(max_length=100,null=True)
    current_credit = models.DecimalField(max_digits=10, decimal_places=2,null=True)
    creditor=models.DecimalField(max_digits=10, decimal_places=2,null=True)
    debitor=models.DecimalField(max_digits=10, decimal_places=2,null=True)
    final_credit=models.DecimalField(max_digits=10, decimal_places=2,null=True)
    branch = models.ForeignKey("Branch", on_delete=models.SET_NULL,null=True)
    deduction  = models.ForeignKey("Deduction", on_delete=models.CASCADE,null=True)
    advance = models.ForeignKey("Advance", on_delete=models.CASCADE,null=True)
    shift = models.ForeignKey("Shift", on_delete=models.SET_NULL,null=True)
    commission_reckoning = models.ForeignKey("CommissionReckoning", on_delete=models.SET_NULL,null=True)
    reckoning = models.ForeignKey("Reckoning", on_delete=models.SET_NULL,null=True)
    
    


class BranchCreditProgress(models.Model):
    date   = models.DateTimeField(_("date"),auto_now_add=True, auto_now=False,null=True)
    start_credit_amount = models.DecimalField(max_digits=10, decimal_places=2,null=True)
    credit_payment_total = models.DecimalField(max_digits=10, decimal_places=2,null=True,default=0)
    cash_payment_total = models.DecimalField(max_digits=10, decimal_places=2,null=True,default=0)
    total_income = models.DecimalField(max_digits=10, decimal_places=2,null=True,default=0)
    total_commissions = models.DecimalField(max_digits=10, decimal_places=2,null=True,default=0)
    total_paid_commissions = models.DecimalField(max_digits=10, decimal_places=2,null=True,default=0)
    total_remaining_commissions = models.DecimalField(max_digits=10, decimal_places=2,null=True,default=0)
    total_purchases_amount = models.DecimalField(max_digits=10, decimal_places=2,null=True,default=0)
    total_incidental_purchases_amount = models.DecimalField(max_digits=10, decimal_places=2,null=True,default=0)
    credit = models.DecimalField(max_digits=10, decimal_places=2,null=True,default=0)
    total_deductions = models.DecimalField(max_digits=10, decimal_places=2,null=True,default=0)
    total_cash_feed = models.DecimalField(max_digits=10, decimal_places=2,null=True,default=0)
    final_credit = models.DecimalField(max_digits=10, decimal_places=2,null=True)
    shift = models.ForeignKey("Shift", on_delete=models.SET_NULL,null=True)
    cashier_feed = models.ForeignKey("CashierFeed", on_delete=models.SET_NULL,null=True)
    branch = models.ForeignKey("Branch", on_delete=models.SET_NULL,null=True)


# class Reckoning(models.Model):
#     employee = models.ForeignKey("Employee", on_delete=models.SET_NULL,null=True)
#     credit = models.DecimalField(max_digits=10, decimal_places=2,null=True)
#     dues = models.DecimalField(max_digits=10, decimal_places=2,null=True)
#     deduction_amount = models.DecimalField(max_digits=10, decimal_places=2,null=True)
#     statement = models.CharField(max_length=100,null=True)
#     total = models.DecimalField(max_digits=10, decimal_places=2,null=True)
#     paid_amount = models.DecimalField(max_digits=10, decimal_places=2,null=True)
#     remaining_amount = models.DecimalField(max_digits=10, decimal_places=2,null=True)
#     date = models.DateTimeField(_("date"),auto_now_add=True, auto_now=False,null=True)
#     branch = models.ForeignKey("Branch", on_delete=models.SET_NULL,null=True)
#     cashier_cash_progress = models.ForeignKey("CashierCashProgress", on_delete=models.SET_NULL,null=True)
#     branch_credit_progress = models.ForeignKey("BranchCreditProgress", on_delete=models.SET_NULL,null=True)

# class ReckoningTraceHistory(models.Model):
#     reckoning = models.ForeignKey("Reckoning", on_delete=models.SET_NULL,null=True)
#     employee = models.ForeignKey("Employee", on_delete=models.SET_NULL,null=True)
#     commission = models.ForeignKey("Commission", on_delete=models.SET_NULL,null=True)
#     deducted_amount = models.DecimalField(max_digits=10, decimal_places=2,null=True)
#     branch = models.ForeignKey("Branch", on_delete=models.SET_NULL,null=True)
#     date = models.DateTimeField(_("date"),auto_now_add=True, auto_now=False,null=True)


class Reckoning(models.Model):
    total_dues = models.DecimalField(max_digits=10, decimal_places=2,null=True)
    total_deductions = models.DecimalField(max_digits=10, decimal_places=2,null=True)
    total_remainings = models.DecimalField(max_digits=10, decimal_places=2,null=True)
    date_from = models.DateTimeField(_("date_from"),auto_now_add=False, auto_now=False,null=True)
    date_to = models.DateTimeField(_("date_to"),auto_now_add=False, auto_now=False,null=True)
    date = models.DateTimeField(_("date"),auto_now_add=True, auto_now=False,null=True)
    branch = models.ForeignKey("Branch", on_delete=models.SET_NULL,null=True)
    cashier_cash_progress = models.ForeignKey("CashierCashProgress", on_delete=models.SET_NULL,null=True)
    branch_credit_progress = models.ForeignKey("BranchCreditProgress", on_delete=models.SET_NULL,null=True)

class ReckoningDetail(models.Model):
    reckoning = models.ForeignKey("Reckoning", on_delete=models.CASCADE,null=True)
    employee = models.ForeignKey("Employee", on_delete=models.SET_NULL,null=True)
    commission = models.ForeignKey("Commission", on_delete=models.SET_NULL,null=True)
    remaining_dues = models.DecimalField(max_digits=10, decimal_places=2,null=True)
    deducted_amount = models.DecimalField(max_digits=10, decimal_places=2,null=True)
    statement = models.CharField(max_length=100,null=True)

# class CommissionReckoning(models.Model):
#     employee = models.ForeignKey("Employee", on_delete=models.SET_NULL,null=True)
#     due = models.DecimalField(max_digits=10, decimal_places=2,null=True)
#     paid = models.DecimalField(max_digits=10, decimal_places=2,null=True)
#     remaining = models.DecimalField(max_digits=10, decimal_places=2,null=True)
#     date = models.DateTimeField(_("date"),auto_now_add=True, auto_now=False,null=True)
#     branch = models.ForeignKey("Branch", on_delete=models.SET_NULL,null=True)
#     cashier_cash_progress = models.ForeignKey("CashierCashProgress", on_delete=models.SET_NULL,null=True)
#     employee_credit = models.ForeignKey("EmployeeCredit", on_delete=models.SET_NULL,null=True)

# class CommissionReckoningTraceHistory(models.Model):
#     commission_reckoning = models.ForeignKey("CommissionReckoning", on_delete=models.SET_NULL,null=True)
#     employee = models.ForeignKey("Employee", on_delete=models.SET_NULL,null=True)
#     commission = models.ForeignKey("Commission", on_delete=models.SET_NULL,null=True)
#     paid_amount = models.DecimalField(max_digits=10, decimal_places=2,null=True)
#     branch = models.ForeignKey("Branch", on_delete=models.SET_NULL,null=True)
#     date = models.DateTimeField(_("date"),auto_now_add=True, auto_now=False,null=True)

class CommissionReckoning(models.Model):
    total_dues = models.DecimalField(max_digits=10, decimal_places=2,null=True)
    total_paid = models.DecimalField(max_digits=10, decimal_places=2,null=True)
    total_remainings = models.DecimalField(max_digits=10, decimal_places=2,null=True)
    date_from = models.DateTimeField(_("date_from"),auto_now_add=False, auto_now=False,null=True)
    date_to = models.DateTimeField(_("date_to"),auto_now_add=False, auto_now=False,null=True)
    date = models.DateTimeField(_("date"),auto_now_add=True, auto_now=False,null=True)
    branch = models.ForeignKey("Branch", on_delete=models.SET_NULL,null=True)
    cashier_cash_progress = models.ForeignKey("CashierCashProgress", on_delete=models.SET_NULL,null=True)
    employee_credit = models.ForeignKey("EmployeeCredit", on_delete=models.SET_NULL,null=True)

class CommissionReckoningDetail(models.Model):
    commission_reckoning = models.ForeignKey("CommissionReckoning", on_delete=models.CASCADE,null=True)
    employee = models.ForeignKey("Employee", on_delete=models.SET_NULL,null=True)
    commission = models.ForeignKey("Commission", on_delete=models.SET_NULL,null=True)
    remaining_dues = models.DecimalField(max_digits=10, decimal_places=2,null=True)
    paid_amount = models.DecimalField(max_digits=10, decimal_places=2,null=True)
    
class EmpSalary(models.Model):
    PAID = 'paid'
    UNPAID = 'unpaid'
    SALARY_STATUS = [
       (PAID, _('paid')),
       (UNPAID, _('unpaid')),
    ]
    employee = models.ForeignKey("Employee", on_delete=models.SET_NULL,null=True)
    amount = models.DecimalField(max_digits=10, decimal_places=2,null=True)
    branch = models.ForeignKey("Branch", on_delete=models.SET_NULL,null=True)
    date = models.DateTimeField(_("date"),auto_now_add=True, auto_now=False,null=True)
    status = models.CharField(_('status'),max_length=100, choices=SALARY_STATUS,default=UNPAID)


class SalaryReckoning(models.Model):
    empsalary = models.ForeignKey("EmpSalary", on_delete=models.SET_NULL,null=True)
    deduction_amount = models.DecimalField(max_digits=10, decimal_places=2,default=0)
    remaining_amount = models.DecimalField(max_digits=10, decimal_places=2,default=0)
    branch = models.ForeignKey("Branch", on_delete=models.SET_NULL,null=True)
    date = models.DateTimeField(_("date"),auto_now_add=True, auto_now=False,null=True)



# -------------------------------------------------------------service Provider Model for general expenses---------------------------------------------------------------
class ServiceProvider(models.Model):
    name = models.CharField(_('name'),max_length=50)
    tax_status = models.BooleanField(_('tax_status'),default=False)
    tax_number = models.CharField(_('tax_number'),max_length=15,null=True)
    salon = models.ForeignKey("main.Salon",verbose_name=_('salon'), on_delete=models.SET_NULL, null=True)

    def __str__(self):
        return self.name
# -------------------------------------------------------------general expenses items model---------------------------------------------------------------
class GeneralExpensesItem(models.Model):
    name = models.CharField(_('name'),max_length=50)
    tax_status = models.BooleanField(_('tax_status'),default=False)
    branch = models.ForeignKey("Branch", on_delete=models.SET_NULL,null=True)

    def __str__(self):
        return self.name
# -------------------------------------------------------------general expenses model---------------------------------------------------------------
class GeneralExpense(models.Model):
    item = models.ForeignKey("GeneralExpensesItem", on_delete=models.SET_NULL,null=True)
    item_name = models.CharField(_('item name'),max_length=50)
    item_price = models.DecimalField(max_digits=10, decimal_places=2,default=0)
    service_provider = models.ForeignKey("ServiceProvider", on_delete=models.SET_NULL,null=True)
    total_ex_vat = models.DecimalField(max_digits=10, decimal_places=2,default=0)
    vat_amount = models.DecimalField(max_digits=10, decimal_places=2,default=0)
    total = models.DecimalField(max_digits=10, decimal_places=2,default=0)
    branch = models.ForeignKey("Branch", on_delete=models.SET_NULL,null=True)
    date_created = models.DateTimeField(_("date"),auto_now_add=True, auto_now=False,null=True)



class CashierFeed(models.Model):
    amount = models.DecimalField(max_digits=10, decimal_places=2,default=0)
    cashier_start_credit = models.DecimalField(max_digits=10, decimal_places=2,default=0)
    cashier_final_credit = models.DecimalField(max_digits=10, decimal_places=2,default=0)
    branch = models.ForeignKey("Branch", on_delete=models.SET_NULL,null=True)
    date_created = models.DateTimeField(_("date"),auto_now_add=True, auto_now=False,null=True)


class EmployeeReckoning(models.Model):
    employee = models.ForeignKey("Employee", on_delete=models.SET_NULL,null=True)
    user = models.ForeignKey(CustomUser, on_delete=models.SET_NULL,null=True)
    total_creditor = models.DecimalField(max_digits=10, decimal_places=2,default=0)
    total_debitor = models.DecimalField(max_digits=10, decimal_places=2,default=0)
    final_credit = models.DecimalField(max_digits=10, decimal_places=2,default=0)
    branch = models.ForeignKey("Branch", on_delete=models.SET_NULL,null=True)
    date_created = models.DateTimeField(_("date"),auto_now_add=True, auto_now=False,null=True)
