from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("store", "0019_product_price_adjustments_and_orderitem_selections"),
    ]

    operations = [
        migrations.AddField(
            model_name="product",
            name="variant_price_overrides",
            field=models.TextField(
                blank=True,
                help_text="Optional exact combination prices, e.g. white_gold|single:700, white_gold|pair:1300, yellow_gold|single:650.",
            ),
        ),
    ]
