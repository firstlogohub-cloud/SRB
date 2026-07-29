from decimal import Decimal

from django.core.management.base import BaseCommand, CommandError

from members.models import Package


PACKAGE_SPECS = (
    {
        "plan_code": "basic",
        "name": "الباقة الأساسية",
        "days": 30,
        "price": Decimal("240.00"),
        "secondary_price": Decimal("300.00"),
        "access_level": "basic",
        "show_on_picker": True,
        "is_featured": False,
        "sort_order": 10,
    },
    {
        "plan_code": "premium",
        "name": "الباقة المتكاملة",
        "days": 30,
        "price": Decimal("299.00"),
        "secondary_price": Decimal("399.00"),
        "access_level": "premium",
        "show_on_picker": True,
        "is_featured": True,
        "sort_order": 20,
    },
)


class Command(BaseCommand):
    help = (
        "Create the new subscription packages manually. Existing package rows "
        "are never changed unless --update-existing and --confirm are both supplied."
    )

    def add_arguments(self, parser):
        parser.add_argument("--update-existing", action="store_true")
        parser.add_argument("--confirm", action="store_true")
        parser.add_argument("--dry-run", action="store_true")

    def handle(self, *args, **options):
        if options["update_existing"] and not options["confirm"]:
            raise CommandError("--update-existing requires --confirm")

        created = updated = skipped = 0
        for spec in PACKAGE_SPECS:
            package = Package.objects.filter(plan_code=spec["plan_code"]).first()
            if package:
                if not options["update_existing"]:
                    skipped += 1
                    continue
                updated += 1
                if not options["dry_run"]:
                    for field, value in spec.items():
                        setattr(package, field, value)
                    package.save(update_fields=list(spec))
                continue

            created += 1
            if not options["dry_run"]:
                Package.objects.create(**spec)

        mode = "DRY RUN: " if options["dry_run"] else ""
        self.stdout.write(
            self.style.SUCCESS(
                f"{mode}created={created}, updated={updated}, skipped={skipped}"
            )
        )
