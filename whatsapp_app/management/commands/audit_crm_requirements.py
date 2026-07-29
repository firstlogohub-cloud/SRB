from django.core.management.base import BaseCommand
from django.db import connection
from django_tenants.utils import schema_context

from tenants.models import Salon


REQUIRED_COLUMNS = {
    "main_customer": ["gender", "birth_date", "whatsapp_opt_out"],
}

REQUIRED_PUBLIC_TABLES = [
    "whatsapp_app_whatsappcrmsettings",
    "whatsapp_app_whatsappcampaign",
]


class Command(BaseCommand):
    help = "Audit every tenant schema for WhatsApp CRM tables and customer fields."

    def add_arguments(self, parser):
        parser.add_argument("--schema", default="", help="Audit one tenant schema only.")

    def handle(self, *args, **options):
        with schema_context("public"):
            salons = Salon.objects.all().order_by("schema_name")
            if options["schema"]:
                salons = salons.filter(schema_name=options["schema"])
            salons = list(salons)
            public_problems = self._public_schema_problems()
            if public_problems:
                for problem in public_problems:
                    self.stdout.write(self.style.ERROR("public: %s" % problem))
                failed.append(("public", public_problems))

        failed = []
        existing_schemas = self._existing_schemas()
        for salon in salons:
            if salon.schema_name == "public":
                continue
            if salon.schema_name not in existing_schemas:
                self.stdout.write(
                    self.style.WARNING("%s: skipped, database schema does not exist" % salon.schema_name)
                )
                continue
            try:
                with schema_context(salon.schema_name):
                    problems = self._schema_problems(salon.schema_name)
                if problems:
                    failed.append((salon.schema_name, problems))
                    self.stdout.write(self.style.ERROR("%s: %s" % (salon.schema_name, ", ".join(problems))))
                else:
                    self.stdout.write(self.style.SUCCESS("%s: OK" % salon.schema_name))
            except Exception as exc:
                failed.append((salon.schema_name, [str(exc)]))
                self.stdout.write(self.style.ERROR("%s: %s" % (salon.schema_name, exc)))

        if failed:
            raise SystemExit("%s schema(s) missing CRM requirements." % len(failed))
        self.stdout.write(self.style.SUCCESS("All tenant schemas include CRM requirements."))

    def _public_schema_problems(self):
        with connection.cursor() as cursor:
            cursor.execute(
                "select table_name from information_schema.tables where table_schema = 'public'"
            )
            tables = {row[0] for row in cursor.fetchall()}
        return [
            "missing table %s" % table
            for table in REQUIRED_PUBLIC_TABLES
            if table not in tables
        ]

    def _existing_schemas(self):
        with connection.cursor() as cursor:
            cursor.execute("select schema_name from information_schema.schemata")
            return {row[0] for row in cursor.fetchall()}

    def _schema_problems(self, schema_name):
        with connection.cursor() as cursor:
            cursor.execute(
                "select table_name from information_schema.tables where table_schema = %s",
                [schema_name],
            )
            tables = {row[0] for row in cursor.fetchall()}
        problems = []

        with connection.cursor() as cursor:
            for table, columns in REQUIRED_COLUMNS.items():
                if table not in tables:
                    problems.append("missing table %s" % table)
                    continue
                cursor.execute(
                    """
                    select column_name
                    from information_schema.columns
                    where table_schema = %s and table_name = %s
                    """,
                    [schema_name, table],
                )
                existing = {row[0] for row in cursor.fetchall()}
                for column in columns:
                    if column not in existing:
                        problems.append("missing column %s.%s" % (table, column))
        return problems
