from decimal import Decimal

from django.db import migrations


def seed_two_subscription_packages(apps, schema_editor):
    Package = apps.get_model("members", "Package")
    Package.objects.update(show_on_picker=False, is_featured=False)

    packages = [
        {
            "plan_code": "basic",
            "name": "الباقة الأساسية",
            "name_en": "Basic Operations",
            "days": 30,
            "price": Decimal("200.00"),
            "secondary_price": Decimal("2200.00"),
            "access_level": "basic",
            "badge_text": "الباقة الأساسية",
            "badge_text_en": "Basic Operations",
            "short_description": "تشغيل أساسي للمبيعات والفواتير والموظفين والتقارير.",
            "short_description_en": "Core sales, invoices, employees, and reports.",
            "features": "\n".join([
                "الفاتورة الإلكترونية (ZATCA)",
                "فواتير المبيعات",
                "إدارة الخدمات والمنتجات والأسعار",
                "إدارة الموظفين",
                "الصندوق والكاشير",
                "فتح وإغلاق اليومية",
                "المستخدمين والصلاحيات الأساسية",
                "التقارير المالية والتشغيلية",
                "تقرير الضريبة",
                "تقرير اليوميات",
                "تقرير الخدمات",
                "تقرير الموظفين إجمالي",
            ]),
            "features_en": "\n".join([
                "Electronic invoice integration (ZATCA)",
                "Sales invoices",
                "Services, products, and pricing",
                "Employee management",
                "Cashbox and cashier",
                "Open and close daily shift",
                "Users and basic permissions",
                "Financial and operational reports",
                "Tax report",
                "Daily report",
                "Services report",
                "Total employee report",
            ]),
            "cta_label": "اشترك",
            "cta_label_en": "Subscribe",
            "is_featured": False,
            "sort_order": 10,
        },
        {
            "plan_code": "professional",
            "name": "الباقة الاحترافية",
            "name_en": "Professional",
            "days": 30,
            "price": Decimal("299.00"),
            "secondary_price": Decimal("2999.00"),
            "access_level": "premium",
            "badge_text": "الباقة الاحترافية",
            "badge_text_en": "Professional",
            "short_description": "كل العمليات الأساسية بالإضافة للحجوزات وCRM والمشتريات والرواتب والمخزون.",
            "short_description_en": "All Basic features plus bookings, CRM, purchases, payroll, and inventory.",
            "features": "\n".join([
                "كل مميزات الباقة الأساسية",
                "فواتير المشتريات",
                "إدارة الموردين",
                "الرواتب",
                "العمولات",
                "السلف والخصومات",
                "تصفية العمولات",
                "تقرير الأرباح والخسائر",
                "تقرير المصروفات والمشتريات",
                "تقرير مسير الرواتب",
                "تقرير الموظفين إجمالي ومفصل",
                "تقرير المشتريات",
                "الحجوزات وإدارة المواعيد",
                "صفحة حجز وأوقات العملاء",
                "إدارة العملاء (CRM)",
                "سجل العميل وتاريخ الخدمات",
                "رسائل وتواصل العملاء",
                "تذكير المواعيد تلقائيا",
                "تتبع كميات المخزون",
                "تنبيهات نفاد الكميات",
                "تعدد الفروع",
            ]),
            "features_en": "\n".join([
                "Everything in Basic Operations",
                "Purchase invoices",
                "Supplier management",
                "Payroll",
                "Commissions",
                "Advances and deductions",
                "Commission settlement",
                "Profit and loss report",
                "Expense and purchase reports",
                "Payroll register report",
                "Total and detailed employee reports",
                "Purchase report",
                "Bookings and appointment management",
                "Customer booking page and appointment times",
                "Customer CRM",
                "Customer history and service records",
                "Customer messaging and communication",
                "Automatic appointment reminders",
                "Inventory quantity tracking",
                "Low stock alerts",
                "Multiple branches",
            ]),
            "cta_label": "اشترك",
            "cta_label_en": "Subscribe",
            "is_featured": True,
            "sort_order": 20,
        },
    ]

    for spec in packages:
        package = Package.objects.filter(plan_code=spec["plan_code"]).order_by("id").first()
        if package is None and spec["plan_code"] == "professional":
            package = Package.objects.filter(plan_code="premium").order_by("id").first()
        if package is None:
            package = Package(plan_code=spec["plan_code"])
        for field, value in spec.items():
            setattr(package, field, value)
        package.show_on_picker = True
        package.save()


class Migration(migrations.Migration):
    dependencies = [
        ("members", "0005_package_english_fields"),
    ]

    operations = [
    ]
