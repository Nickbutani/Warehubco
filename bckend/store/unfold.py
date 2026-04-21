from decimal import Decimal

from django.db.models import Count, Sum
from django.urls import reverse
from django.utils import timezone

from .models import CartItem, Coupon, Order, OrderItem, Product, ShippingRule, TaxRule


def environment_callback(request):
    return ["Production", "purple"]


def _currency(value: Decimal | None) -> str:
    amount = value or Decimal("0.00")
    return f"${amount:,.2f}"


def dashboard_callback(request, context):
    try:
        today = timezone.localdate()
        paid_orders = Order.objects.filter(payment_status=Order.PaymentStatus.PAID)
        today_orders = Order.objects.filter(created_at__date=today)
        recent_orders = Order.objects.select_related("user").order_by("-created_at")[:8]
        low_stock_products = Product.objects.filter(stock__lt=10, is_active=True).order_by("stock", "name")[:8]
        products_without_media = Product.objects.filter(media_items__isnull=True).distinct().order_by("name")[:8]

        total_revenue = paid_orders.aggregate(value=Sum("total")).get("value") or Decimal("0.00")
        today_revenue = paid_orders.filter(created_at__date=today).aggregate(value=Sum("total")).get("value") or Decimal(
            "0.00"
        )
        total_orders = Order.objects.count()
        pending_orders = Order.objects.filter(status=Order.Status.PENDING).count()
        paid_order_count = Order.objects.filter(status=Order.Status.PAID).count()
        shipped_orders = Order.objects.filter(status=Order.Status.SHIPPED).count()
        delivered_orders = Order.objects.filter(status=Order.Status.DELIVERED).count()
        cancelled_orders = Order.objects.filter(status=Order.Status.CANCELLED).count()
        unpaid_orders = Order.objects.filter(payment_status=Order.PaymentStatus.UNPAID).count()

        active_products = Product.objects.filter(is_active=True).count()
        featured_products = Product.objects.filter(is_featured=True, is_active=True).count()
        inactive_products = Product.objects.filter(is_active=False).count()
        low_stock_count = Product.objects.filter(stock__lt=10, is_active=True).count()
        out_of_stock_count = Product.objects.filter(stock=0, is_active=True).count()
        inventory_units = Product.objects.filter(is_active=True).aggregate(value=Sum("stock")).get("value") or 0

        active_cart_items = CartItem.objects.count()
        active_tax_rules = TaxRule.objects.filter(is_active=True)
        active_shipping_rules = ShippingRule.objects.filter(is_active=True)
        active_coupons = Coupon.objects.filter(is_active=True).count()

        top_products = (
            OrderItem.objects.filter(order__payment_status=Order.PaymentStatus.PAID)
            .values("product__name")
            .annotate(total_qty=Sum("quantity"))
            .order_by("-total_qty", "product__name")[:5]
        )
        category_mix = Product.objects.filter(is_active=True).values("category").annotate(total=Count("id")).order_by("-total")

        context.update(
            {
                "dashboard_header": {
                    "title": "Operations Console",
                    "description": "Monitor orders, inventory health, pricing rules, and storefront readiness from one admin workspace.",
                    "eyebrow": "Celestine Elite Admin",
                    "today_label": today.strftime("%B %d, %Y"),
                },
                "dashboard_primary_cards": [
                    {
                        "title": "Gross Revenue",
                        "value": _currency(total_revenue),
                        "meta": "Paid orders only",
                    },
                    {
                        "title": "Revenue Today",
                        "value": _currency(today_revenue),
                        "meta": f"{today_orders.count()} orders today",
                    },
                    {
                        "title": "Pending Orders",
                        "value": str(pending_orders),
                        "meta": "Needs review or fulfillment",
                    },
                    {
                        "title": "Low Stock Items",
                        "value": str(low_stock_count),
                        "meta": "Below 10 units",
                    },
                ],
                "dashboard_secondary_cards": [
                    {
                        "title": "Active Products",
                        "value": str(active_products),
                    },
                    {
                        "title": "Featured Products",
                        "value": str(featured_products),
                    },
                    {
                        "title": "Open Cart Items",
                        "value": str(active_cart_items),
                    },
                    {
                        "title": "Inventory Units",
                        "value": str(inventory_units),
                    },
                ],
                "dashboard_quick_links": [
                    {
                        "title": "Orders",
                        "description": "Review customer orders, payment state, and fulfillment status.",
                        "url": reverse("admin:store_order_changelist"),
                        "meta": f"{total_orders} total",
                    },
                    {
                        "title": "Products",
                        "description": "Manage catalog items, featured placements, and stock levels.",
                        "url": reverse("admin:store_product_changelist"),
                        "meta": f"{active_products} active",
                    },
                    {
                        "title": "Coupons",
                        "description": "Create and maintain promotional offers and discount codes.",
                        "url": reverse("admin:store_coupon_changelist"),
                        "meta": f"{active_coupons} active",
                    },
                    {
                        "title": "Pricing Rules",
                        "description": "Update shipping and tax rules used during checkout.",
                        "url": reverse("admin:store_shippingrule_changelist"),
                        "meta": f"{active_shipping_rules.count()} shipping rules",
                    },
                ],
                "dashboard_order_pipeline": [
                    {"label": "Pending", "value": pending_orders},
                    {"label": "Paid", "value": paid_order_count},
                    {"label": "Shipped", "value": shipped_orders},
                    {"label": "Delivered", "value": delivered_orders},
                    {"label": "Cancelled", "value": cancelled_orders},
                    {"label": "Unpaid", "value": unpaid_orders},
                ],
                "dashboard_recent_orders": recent_orders,
                "dashboard_low_stock_products": low_stock_products,
                "dashboard_products_without_media": products_without_media,
                "dashboard_top_products": top_products,
                "dashboard_category_mix": category_mix,
                "dashboard_active_tax_rule_count": active_tax_rules.count(),
                "dashboard_active_shipping_rule_count": active_shipping_rules.count(),
                "dashboard_tax_rules_preview": active_tax_rules.order_by("priority", "country_code", "state_code")[:8],
                "dashboard_shipping_rules_preview": active_shipping_rules.order_by(
                    "priority", "country_code", "-min_subtotal"
                )[:8],
                "dashboard_tax_rules_changelist_url": reverse("admin:store_taxrule_changelist"),
                "dashboard_shipping_rules_changelist_url": reverse("admin:store_shippingrule_changelist"),
                "dashboard_tax_rules_add_url": reverse("admin:store_taxrule_add"),
                "dashboard_shipping_rules_add_url": reverse("admin:store_shippingrule_add"),
                "dashboard_product_add_url": reverse("admin:store_product_add"),
                "dashboard_order_changelist_url": reverse("admin:store_order_changelist"),
                "dashboard_coupon_add_url": reverse("admin:store_coupon_add"),
                "dashboard_totals": {
                    "total_orders": total_orders,
                    "inactive_products": inactive_products,
                    "out_of_stock_count": out_of_stock_count,
                },
            }
        )
    except Exception:
        context.update(
            {
                "dashboard_header": {
                    "title": "Operations Console",
                    "description": "Dashboard data is temporarily unavailable.",
                    "eyebrow": "Celestine Elite Admin",
                    "today_label": "",
                },
                "dashboard_primary_cards": [],
                "dashboard_secondary_cards": [],
                "dashboard_quick_links": [],
                "dashboard_order_pipeline": [],
                "dashboard_recent_orders": [],
                "dashboard_low_stock_products": [],
                "dashboard_products_without_media": [],
                "dashboard_top_products": [],
                "dashboard_category_mix": [],
                "dashboard_active_tax_rule_count": 0,
                "dashboard_active_shipping_rule_count": 0,
                "dashboard_tax_rules_preview": [],
                "dashboard_shipping_rules_preview": [],
                "dashboard_tax_rules_changelist_url": "",
                "dashboard_shipping_rules_changelist_url": "",
                "dashboard_tax_rules_add_url": "",
                "dashboard_shipping_rules_add_url": "",
                "dashboard_product_add_url": "",
                "dashboard_order_changelist_url": "",
                "dashboard_coupon_add_url": "",
                "dashboard_totals": {
                    "total_orders": 0,
                    "inactive_products": 0,
                    "out_of_stock_count": 0,
                },
            }
        )

    return context
