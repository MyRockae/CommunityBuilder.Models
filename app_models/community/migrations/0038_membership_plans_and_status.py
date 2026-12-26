from decimal import Decimal

import django.core.validators
import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("community", "0037_communitymember_left_at"),
    ]

    operations = [
        migrations.AddField(
            model_name="communitymember",
            name="status",
            field=models.CharField(
                choices=[
                    ("pending_approval", "Awaiting approval"),
                    ("pending_plan", "Choose a plan"),
                    ("active", "Active"),
                ],
                db_index=True,
                default="active",
                help_text="Membership lifecycle: pending_approval, pending_plan, or active. Blocked is tracked separately.",
                max_length=32,
            ),
        ),
        migrations.AlterField(
            model_name="communitymember",
            name="role",
            field=models.CharField(
                choices=[
                    ("owner", "Owner"),
                    ("co_owner", "Co-Owner"),
                    ("moderator", "Moderator"),
                    ("contributor", "Contributor"),
                    ("member", "Member"),
                ],
                default="member",
                max_length=20,
            ),
        ),
        migrations.CreateModel(
            name="CommunityPlan",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("name", models.CharField(max_length=255)),
                ("description", models.TextField(blank=True, null=True)),
                ("benefits", models.JSONField(blank=True, default=dict)),
                ("is_free", models.BooleanField(default=False)),
                ("is_default", models.BooleanField(default=False)),
                ("is_draft", models.BooleanField(default=True)),
                ("is_active", models.BooleanField(default=False)),
                ("is_archived", models.BooleanField(default=False)),
                ("is_recommended", models.BooleanField(default=False)),
                ("display_order", models.PositiveIntegerField(default=0)),
                (
                    "billing_period",
                    models.CharField(
                        choices=[
                            ("monthly", "Monthly"),
                            ("yearly", "Yearly"),
                            ("lifetime", "Lifetime"),
                            ("custom", "Custom"),
                        ],
                        default="monthly",
                        max_length=20,
                    ),
                ),
                ("custom_period_start_at", models.DateTimeField(blank=True, null=True)),
                ("custom_period_end_at", models.DateTimeField(blank=True, null=True)),
                (
                    "trial_days",
                    models.PositiveIntegerField(
                        blank=True,
                        help_text="Optional free trial length in days for paid plans. Null or 0 means no trial.",
                        null=True,
                    ),
                ),
                ("referral_bonus_enabled", models.BooleanField(default=False)),
                (
                    "referral_bonus_percent",
                    models.DecimalField(
                        decimal_places=2,
                        default=Decimal("0.00"),
                        max_digits=5,
                        validators=[
                            django.core.validators.MinValueValidator(Decimal("0.00")),
                            django.core.validators.MaxValueValidator(Decimal("50.00")),
                        ],
                    ),
                ),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                (
                    "community",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="community_plans",
                        to="community.community",
                    ),
                ),
            ],
            options={
                "verbose_name": "Community plan",
                "verbose_name_plural": "Community plans",
                "db_table": "CommunityPlan",
                "ordering": ["display_order", "created_at"],
                "unique_together": {("community", "name")},
            },
        ),
        migrations.CreateModel(
            name="CommunityPlanPrice",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("currency", models.CharField(max_length=3)),
                (
                    "billing_period",
                    models.CharField(
                        choices=[
                            ("monthly", "Monthly"),
                            ("yearly", "Yearly"),
                            ("lifetime", "Lifetime"),
                            ("custom", "Custom"),
                        ],
                        default="monthly",
                        max_length=20,
                    ),
                ),
                ("amount", models.DecimalField(decimal_places=2, max_digits=10)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                (
                    "community_plan",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="prices",
                        to="community.communityplan",
                    ),
                ),
            ],
            options={
                "verbose_name": "Community plan price",
                "verbose_name_plural": "Community plan prices",
                "db_table": "CommunityPlanPrice",
            },
        ),
        migrations.CreateModel(
            name="CommunityPlanGroup",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                (
                    "community_group",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="plan_links",
                        to="community.communitygroup",
                    ),
                ),
                (
                    "community_plan",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="plan_groups",
                        to="community.communityplan",
                    ),
                ),
            ],
            options={
                "verbose_name": "Community plan group",
                "verbose_name_plural": "Community plan groups",
                "db_table": "CommunityPlanGroup",
            },
        ),
        migrations.AddConstraint(
            model_name="communityplan",
            constraint=models.UniqueConstraint(
                condition=models.Q(("is_archived", False), ("is_default", True)),
                fields=("community",),
                name="communityplan_one_default_per_community",
            ),
        ),
        migrations.AddConstraint(
            model_name="communityplan",
            constraint=models.UniqueConstraint(
                condition=models.Q(("is_archived", False), ("is_recommended", True)),
                fields=("community",),
                name="communityplan_one_recommended_per_community",
            ),
        ),
        migrations.AddConstraint(
            model_name="communityplanprice",
            constraint=models.UniqueConstraint(
                fields=("community_plan", "currency", "billing_period"),
                name="communityplanprice_unique_plan_currency_period",
            ),
        ),
        migrations.AddConstraint(
            model_name="communityplangroup",
            constraint=models.UniqueConstraint(
                fields=("community_plan", "community_group"),
                name="communityplangroup_unique_plan_group",
            ),
        ),
    ]
