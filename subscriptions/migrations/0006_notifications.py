from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ("tenants", "0005_alter_salon_phone_length"),
        ("subscriptions", "0005_srb_whatsapp_templates"),
    ]

    operations = [
        migrations.CreateModel(
            name="Notification",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                (
                    "scope",
                    models.CharField(
                        choices=[("srb", "SRB"), ("salon", "Salon"), ("branch", "Branch"), ("user", "User")],
                        db_index=True,
                        default="user",
                        max_length=20,
                    ),
                ),
                (
                    "notification_type",
                    models.CharField(
                        choices=[
                            ("system", "System"),
                            ("subscription", "Subscription"),
                            ("booking", "Booking"),
                            ("whatsapp", "WhatsApp"),
                            ("finance", "Finance"),
                        ],
                        db_index=True,
                        default="system",
                        max_length=30,
                    ),
                ),
                (
                    "priority",
                    models.CharField(
                        choices=[("info", "Info"), ("success", "Success"), ("warning", "Warning"), ("danger", "Danger")],
                        db_index=True,
                        default="info",
                        max_length=20,
                    ),
                ),
                ("title", models.CharField(max_length=180)),
                ("body", models.TextField(blank=True)),
                ("action_url", models.CharField(blank=True, max_length=500)),
                ("branch_id", models.IntegerField(blank=True, db_index=True, null=True)),
                ("unique_key", models.CharField(blank=True, db_index=True, max_length=180)),
                ("metadata", models.JSONField(blank=True, default=dict)),
                ("is_active", models.BooleanField(db_index=True, default=True)),
                ("created_at", models.DateTimeField(auto_now_add=True, db_index=True)),
                (
                    "actor",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="created_notifications",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
                (
                    "salon",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="notifications",
                        to="tenants.salon",
                    ),
                ),
                (
                    "target_user",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="targeted_notifications",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={"ordering": ["-created_at"]},
        ),
        migrations.CreateModel(
            name="NotificationRead",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("read_at", models.DateTimeField(auto_now_add=True)),
                (
                    "notification",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="reads",
                        to="subscriptions.notification",
                    ),
                ),
                (
                    "user",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="notification_reads",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
        ),
        migrations.AddIndex(
            model_name="notificationread",
            index=models.Index(fields=["user", "read_at"], name="subscriptio_user_id_9ece7b_idx"),
        ),
        migrations.AlterUniqueTogether(
            name="notificationread",
            unique_together={("notification", "user")},
        ),
        migrations.AddIndex(
            model_name="notification",
            index=models.Index(fields=["scope", "salon", "branch_id", "created_at"], name="subscriptio_scope_a69041_idx"),
        ),
        migrations.AddIndex(
            model_name="notification",
            index=models.Index(fields=["target_user", "created_at"], name="subscriptio_target__aa0f85_idx"),
        ),
        migrations.AddConstraint(
            model_name="notification",
            constraint=models.UniqueConstraint(
                condition=~models.Q(unique_key=""),
                fields=("unique_key",),
                name="unique_non_empty_notification_key",
            ),
        ),
    ]
