import datetime
from decimal import Decimal
from types import SimpleNamespace

from django.test import SimpleTestCase

from members.models import Package
from subscriptions.utils import (
    get_plan_date_until,
    package_days_for_subscription_type,
    package_price_for_subscription_type,
)
from tenants.models import Salon


class AdminRenewalSelectionTests(SimpleTestCase):
    def setUp(self):
        self.package = Package(
            name="Professional",
            days=30,
            price=Decimal("299.00"),
            secondary_price=Decimal("2999.00"),
        )

    def test_monthly_renewal_uses_monthly_price_and_package_days(self):
        self.assertEqual(
            package_price_for_subscription_type(self.package, Salon.SUBSCRIPTION_MONTHLY),
            Decimal("299.00"),
        )
        self.assertEqual(
            package_days_for_subscription_type(self.package, Salon.SUBSCRIPTION_MONTHLY),
            30,
        )

    def test_secondary_renewal_uses_secondary_price_and_year(self):
        self.assertEqual(
            package_price_for_subscription_type(self.package, Salon.SUBSCRIPTION_SECONDARY),
            Decimal("2999.00"),
        )
        self.assertEqual(
            package_days_for_subscription_type(self.package, Salon.SUBSCRIPTION_SECONDARY),
            365,
        )

    def test_secondary_renewal_date_uses_selected_start_date(self):
        request = SimpleNamespace(
            POST={
                "subscription_type": Salon.SUBSCRIPTION_SECONDARY,
                "date_from": "2026-08-01",
            }
        )
        branch = SimpleNamespace(date_to=datetime.date(2026, 7, 31))

        date_to = get_plan_date_until(request, self.package, branch)

        self.assertEqual(date_to.date(), datetime.date(2027, 8, 1))
