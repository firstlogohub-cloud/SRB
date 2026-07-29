from django.core.management.base import BaseCommand, CommandError
from django_tenants.utils import get_tenant_model

from subscriptions.utils import seed_service_images_for_tenant


class Command(BaseCommand):
    help = "Seed default service image rows into tenant schemas."

    def add_arguments(self, parser):
        parser.add_argument(
            "--schema",
            help="Seed only this tenant schema. Defaults to all tenant schemas.",
        )
        parser.add_argument(
            "--source-schema",
            help="Source tenant schema to copy service image paths from. Defaults to settings.SERVICE_IMAGE_SOURCE_SCHEMA or salon2.",
        )

    def handle(self, *args, **options):
        schema = options.get("schema")
        source_schema = options.get("source_schema")
        TenantModel = get_tenant_model()

        if schema:
            if not TenantModel.objects.filter(schema_name=schema).exists():
                raise CommandError(f"Tenant schema does not exist: {schema}")
            schemas = [schema]
        else:
            schemas = list(
                TenantModel.objects.exclude(schema_name="public")
                .order_by("schema_name")
                .values_list("schema_name", flat=True)
            )

        total_inserted = 0
        for tenant_schema in schemas:
            inserted = seed_service_images_for_tenant(
                tenant_schema,
                source_schema=source_schema,
            )
            total_inserted += inserted
            self.stdout.write(f"{tenant_schema}: inserted {inserted} image rows")

        self.stdout.write(self.style.SUCCESS(f"Done. Inserted {total_inserted} image rows."))
