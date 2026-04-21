from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("store", "0017_jewelrycategory_product_category_ref_and_media_color"),
    ]

    operations = [
        migrations.AddField(
            model_name="product",
            name="available_purchase_options",
            field=models.CharField(
                blank=True,
                help_text="Optional purchase options for storefront selection, e.g. single, pair.",
                max_length=120,
            ),
        ),
    ]
