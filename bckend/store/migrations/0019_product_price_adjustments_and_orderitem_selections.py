from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("store", "0018_product_available_purchase_options"),
    ]

    operations = [
        migrations.AddField(
            model_name="product",
            name="material_price_adjustments",
            field=models.CharField(
                blank=True,
                help_text="Optional comma-separated material price adjustments, e.g. white_gold:120, rose_gold:90.",
                max_length=255,
            ),
        ),
        migrations.AddField(
            model_name="product",
            name="purchase_option_price_adjustments",
            field=models.CharField(
                blank=True,
                help_text="Optional comma-separated purchase option price adjustments, e.g. single:0, pair:150.",
                max_length=120,
            ),
        ),
        migrations.AddField(
            model_name="orderitem",
            name="selected_carat",
            field=models.CharField(blank=True, max_length=50),
        ),
        migrations.AddField(
            model_name="orderitem",
            name="selected_color",
            field=models.CharField(blank=True, max_length=50),
        ),
        migrations.AddField(
            model_name="orderitem",
            name="selected_material",
            field=models.CharField(blank=True, max_length=100),
        ),
        migrations.AddField(
            model_name="orderitem",
            name="selected_purchase_type",
            field=models.CharField(blank=True, max_length=20),
        ),
        migrations.AddField(
            model_name="orderitem",
            name="selected_size",
            field=models.CharField(blank=True, max_length=50),
        ),
    ]
