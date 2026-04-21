from decimal import Decimal

from django.contrib.auth.models import User
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from .models import Coupon, Order, OrderItem, Product, ProductVariant


class ProductApiTests(APITestCase):
    def setUp(self):
        self.active_product = Product.objects.create(
            name="Luna Moissanite Ring",
            category=Product.Category.RING,
            description="A silver ring with a luminous center stone.",
            color=Product.Color.WHITE,
            available_colors="white, rose, yellow",
            size=Decimal("6.50"),
            available_sizes="5, 6, 6.5, 7",
            material=Product.Material.STERLING_SILVER,
            available_materials="sterling_silver, 14k_white_gold, 18k_white_gold",
            material_price_adjustments="white_gold:120.00",
            variant_price_overrides="14k_white_gold|single:520.00, 14k_white_gold|pair:980.00, 18k_white_gold|single:620.00, 18k_white_gold|pair:1180.00",
            Carat=Decimal("1.25"),
            available_carats="1.00, 1.25, 1.50",
            available_purchase_options="single, pair",
            purchase_option_price_adjustments="pair:150.00",
            Clarity="VVS1",
            price=Decimal("420.00"),
            stock=4,
            is_featured=True,
            is_active=True,
        )
        Product.objects.create(
            name="Hidden Draft Piece",
            category=Product.Category.OTHER,
            price=Decimal("120.00"),
            stock=1,
            is_active=False,
        )

    def test_product_list_exposes_jewelry_fields_for_active_products(self):
        response = self.client.get(reverse("product-list"))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
        product = response.data[0]

        self.assertEqual(product["name"], self.active_product.name)
        self.assertEqual(product["Clarity"], "VVS1")
        self.assertEqual(product["available_color_options"], ["white", "rose", "yellow"])
        self.assertEqual(product["available_size_options"], ["5", "6", "6.5", "7"])
        self.assertEqual(
            product["available_material_options"],
            ["sterling_silver", "14k_white_gold", "18k_white_gold"],
        )
        self.assertEqual(product["available_carat_options"], ["1.00", "1.25", "1.50"])
        self.assertEqual(product["available_purchase_type_options"], ["single", "pair"])
        self.assertEqual(product["material_price_adjustment_map"]["white_gold"], "120.00")
        self.assertEqual(product["purchase_option_price_adjustment_map"]["pair"], "150.00")
        self.assertEqual(product["variant_price_override_map"]["14k_white_gold|single"], "520.00")
        self.assertEqual(product["variant_price_override_map"]["18k_white_gold|pair"], "1180.00")
        self.assertEqual(product["slug"], self.active_product.slug)


class OrderApiTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="celestine-admin",
            email="admin@example.com",
            password="strong-password-123",
        )

    def test_order_list_requires_authentication(self):
        response = self.client.get(reverse("order-list-create"))

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(response.data["detail"], "Authentication required.")

    def test_authenticated_order_list_only_returns_users_orders(self):
        own_order = Order.objects.create(user=self.user, total=Decimal("99.00"))
        other_user = User.objects.create_user(username="someone-else", password="password-456")
        other_order = Order.objects.create(user=other_user, total=Decimal("55.00"))
        OrderItem.objects.bulk_create(
            [
                OrderItem(
                    order=own_order,
                    product=Product.objects.create(
                        name="Test Ring",
                        category=Product.Category.RING,
                        price=Decimal("99.00"),
                        stock=2,
                    ),
                    quantity=1,
                    price=Decimal("99.00"),
                ),
                OrderItem(
                    order=other_order,
                    product=Product.objects.create(
                        name="Other Necklace",
                        category=Product.Category.NECKLACE,
                        price=Decimal("55.00"),
                        stock=2,
                    ),
                    quantity=1,
                    price=Decimal("55.00"),
                ),
            ]
        )

        self.client.force_authenticate(user=self.user)
        response = self.client.get(reverse("order-list-create"))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]["id"], own_order.id)


class PricingQuoteTests(APITestCase):
    def setUp(self):
        self.product = Product.objects.create(
            name="Celeste Tennis Bracelet",
            category=Product.Category.BRACELET,
            material=Product.Material.SILVER_925,
            color=Product.Color.WHITE,
            price=Decimal("200.00"),
            stock=10,
        )
        Coupon.objects.create(
            code="SAVE10",
            discount_type=Coupon.DiscountType.PERCENT,
            amount=Decimal("10.00"),
            min_subtotal=Decimal("100.00"),
            is_active=True,
        )

    def test_pricing_quote_applies_coupon_tax_and_shipping(self):
        self.product.available_materials = "14k_yellow_gold, 18k_yellow_gold"
        self.product.available_purchase_options = "single, pair"
        self.product.variant_price_overrides = (
            "14k_yellow_gold|single:225.00, "
            "14k_yellow_gold|pair:425.00, "
            "18k_yellow_gold|single:275.00, "
            "18k_yellow_gold|pair:525.00"
        )
        self.product.save(
            update_fields=[
                "available_materials",
                "available_purchase_options",
                "variant_price_overrides",
                "updated_at",
            ]
        )

        response = self.client.post(
            reverse("order-pricing-quote"),
            {
                "item_data": [
                    {
                        "product_id": self.product.id,
                        "quantity": 1,
                        "selected_material": "18k_yellow_gold",
                        "selected_purchase_type": "pair",
                    }
                ],
                "country": "US",
                "state": "IL",
                "coupon_code": "SAVE10",
                "shipping_method": "standard",
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["subtotal"], "525.00")
        self.assertEqual(response.data["discount_amount"], "52.50")
        self.assertEqual(response.data["coupon_code"], "SAVE10")
        self.assertEqual(response.data["tax_amount"], "48.43")
        self.assertEqual(response.data["shipping_amount"], "0.00")
        self.assertEqual(response.data["total"], "520.93")

    def test_pricing_quote_uses_material_only_overrides_without_piece_type(self):
        self.product.available_materials = "14k_yellow_gold, 18k_yellow_gold"
        self.product.available_purchase_options = ""
        self.product.variant_price_overrides = "14k_yellow_gold:225.00, 18k_yellow_gold:275.00"
        self.product.save(
            update_fields=[
                "available_materials",
                "available_purchase_options",
                "variant_price_overrides",
                "updated_at",
            ]
        )

        response = self.client.post(
            reverse("order-pricing-quote"),
            {
                "item_data": [
                    {
                        "product_id": self.product.id,
                        "quantity": 1,
                        "selected_material": "18k_yellow_gold",
                        "selected_purchase_type": "",
                    }
                ],
                "country": "US",
                "state": "IL",
                "coupon_code": "",
                "shipping_method": "standard",
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["subtotal"], "275.00")

    def test_pricing_quote_uses_structured_variant_prices(self):
        ProductVariant.objects.create(
            product=self.product,
            material=Product.Material.YELLOW_GOLD_18K,
            purchase_option=Product.PurchaseOption.PAIR,
            price=Decimal("555.00"),
            stock=2,
            is_active=True,
        )
        response = self.client.post(
            reverse("order-pricing-quote"),
            {
                "item_data": [
                    {
                        "product_id": self.product.id,
                        "quantity": 1,
                        "selected_material": "18k_yellow_gold",
                        "selected_purchase_type": "pair",
                    }
                ],
                "country": "US",
                "state": "IL",
                "coupon_code": "",
                "shipping_method": "standard",
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["subtotal"], "555.00")


class VariantOrderStockTests(APITestCase):
    def test_order_creation_deducts_selected_variant_stock(self):
        product = Product.objects.create(
            name="Variant Earring",
            category=Product.Category.OTHER,
            price=Decimal("100.00"),
            stock=0,
            is_active=True,
        )
        variant = ProductVariant.objects.create(
            product=product,
            material=Product.Material.YELLOW_GOLD_18K,
            purchase_option=Product.PurchaseOption.SINGLE,
            price=Decimal("250.00"),
            stock=3,
            is_active=True,
        )

        response = self.client.post(
            reverse("order-list-create"),
            {
                "guest_email": "guest@example.com",
                "item_data": [
                    {
                        "product_id": product.id,
                        "quantity": 2,
                        "selected_material": "18k_yellow_gold",
                        "selected_purchase_type": "single",
                    }
                ],
                "country": "US",
                "state": "IL",
                "shipping_method": "standard",
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        variant.refresh_from_db()
        product.refresh_from_db()
        self.assertEqual(str(response.data["subtotal"]), "500.00")
        self.assertEqual(variant.stock, 1)
        self.assertEqual(product.stock, 1)
