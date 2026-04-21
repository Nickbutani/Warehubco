from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("store", "0015_alter_product_carat_alter_product_material_and_more"),
    ]

    operations = [
        migrations.AddField(
            model_name="product",
            name="available_carats",
            field=models.CharField(
                blank=True,
                help_text="Optional comma-separated carat options for frontend selection, e.g. 0.50, 1.00, 2.00.",
                max_length=255,
            ),
        ),
        migrations.AddField(
            model_name="product",
            name="available_colors",
            field=models.CharField(
                blank=True,
                help_text="Optional comma-separated color options for frontend selection, e.g. white, yellow, rose.",
                max_length=255,
            ),
        ),
        migrations.AddField(
            model_name="product",
            name="available_materials",
            field=models.CharField(
                blank=True,
                help_text="Optional comma-separated material options for frontend selection, e.g. sterling_silver, white_gold.",
                max_length=255,
            ),
        ),
        migrations.AddField(
            model_name="product",
            name="available_sizes",
            field=models.CharField(
                blank=True,
                help_text="Optional comma-separated size options for frontend selection, e.g. 5, 6, 6.5, 7.",
                max_length=255,
            ),
        ),
    ]
