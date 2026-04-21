from django.db import migrations, models


DEFAULT_CATEGORIES = [
    ("Rings", "ring", 10),
    ("Bracelets", "bracelet", 20),
    ("Necklaces", "necklace", 30),
    ("Watches", "watch", 40),
    ("Other", "other", 99),
]


def seed_categories_and_link_products(apps, schema_editor):
    JewelryCategory = apps.get_model("store", "JewelryCategory")
    Product = apps.get_model("store", "Product")

    slug_to_category = {}
    for name, slug, sort_order in DEFAULT_CATEGORIES:
        category, _ = JewelryCategory.objects.get_or_create(
            slug=slug,
            defaults={"name": name, "sort_order": sort_order, "is_active": True},
        )
        slug_to_category[slug] = category

    for product_id, category_slug in Product.objects.values_list("id", "category"):
        category = slug_to_category.get(category_slug)
        if category:
            Product.objects.filter(id=product_id).update(category_ref_id=category.id)


class Migration(migrations.Migration):

    dependencies = [
        ("store", "0016_product_available_options"),
    ]

    operations = [
        migrations.CreateModel(
            name="JewelryCategory",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("name", models.CharField(max_length=80, unique=True)),
                ("slug", models.SlugField(blank=True, max_length=90, unique=True)),
                ("is_active", models.BooleanField(default=True)),
                ("sort_order", models.PositiveIntegerField(default=0)),
            ],
            options={
                "verbose_name_plural": "Jewelry categories",
                "ordering": ["sort_order", "name"],
            },
        ),
        migrations.AddField(
            model_name="product",
            name="category_ref",
            field=models.ForeignKey(blank=True, null=True, on_delete=models.SET_NULL, related_name="products", to="store.jewelrycategory"),
        ),
        migrations.AddField(
            model_name="productmedia",
            name="color",
            field=models.CharField(blank=True, choices=[("white", "White"), ("yellow", "Yellow"), ("rose", "Rose"), ("blue", "Blue"), ("green", "Green"), ("black", "Black"), ("red", "Red"), ("purple", "Purple"), ("other", "Other")], max_length=30),
        ),
        migrations.RunPython(seed_categories_and_link_products, migrations.RunPython.noop),
    ]
