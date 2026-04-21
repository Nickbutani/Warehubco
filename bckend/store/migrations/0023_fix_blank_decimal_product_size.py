from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ("store", "0022_productvariant"),
    ]

    operations = [
        migrations.RunSQL(
            sql="""
                UPDATE store_product
                SET size = NULL
                WHERE typeof(size) = 'text' AND trim(size) = '';
            """,
            reverse_sql=migrations.RunSQL.noop,
        ),
    ]
