from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("store", "0010_order_shipping_method"),
    ]

    operations = [
        migrations.AlterField(
            model_name="order",
            name="payment_provider",
            field=models.CharField(
                choices=[
                    ("stripe", "Stripe"),
                    ("paypal", "PayPal"),
                    ("cod", "Cash on Delivery"),
                    ("manual", "Manual"),
                ],
                default="stripe",
                max_length=20,
            ),
        ),
    ]

