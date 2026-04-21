from django import forms
from django.contrib import admin
from django.db.models import Count
from django.urls import reverse
from django.utils import timezone
from django.utils.html import format_html
from unfold.admin import ModelAdmin, TabularInline

from .models import Cart, CartItem, Coupon, JewelryCategory, Order, OrderItem, Product, ProductMedia, ProductVariant, ShippingRule, TaxRule
from .notifications import send_order_status_email


class CategoryConfigSelect(forms.Select):
    def create_option(self, name, value, label, selected, index, subindex=None, attrs=None):
        option = super().create_option(name, value, label, selected, index, subindex=subindex, attrs=attrs)
        category = getattr(value, "instance", None)
        if category is not None:
            option["attrs"]["data-admin-config"] = (
                '{"uses_piece_type":%s,"uses_size":%s,"uses_carat":%s}'
                % (
                    "true" if category.uses_piece_type else "false",
                    "true" if category.uses_size else "false",
                    "true" if category.uses_carat else "false",
                )
            )
        return option


class OrderItemInline(TabularInline):
    model = OrderItem
    extra = 0
    fields = ["product", "quantity", "price", "line_total"]
    readonly_fields = ["line_total"]
    autocomplete_fields = ["product"]

    @admin.display(description="Line total")
    def line_total(self, obj):
        if not obj or obj.price is None or obj.quantity is None:
            return "-"
        return f"${obj.price * obj.quantity}"


class ProductMediaInline(TabularInline):
    model = ProductMedia
    extra = 1
    fields = ["media_type", "color", "file", "alt_text", "sort_order", "is_primary", "preview"]
    readonly_fields = ["preview"]

    @admin.display(description="Preview")
    def preview(self, obj):
        if not obj or not obj.file:
            return "-"
        if obj.media_type == ProductMedia.MediaType.VIDEO:
            return format_html(
                '<video src="{}" style="height:60px;border-radius:6px;" muted playsinline></video>',
                obj.file.url,
            )
        return format_html('<img src="{}" style="height:60px;border-radius:6px;" />', obj.file.url)


class ProductVariantInline(TabularInline):
    model = ProductVariant
    extra = 0
    fields = ["material", "purchase_option", "price", "stock", "sku", "is_active", "sort_order"]
    ordering = ["sort_order", "material", "purchase_option", "id"]


class ProductAdminForm(forms.ModelForm):
    available_colors = forms.MultipleChoiceField(
        choices=Product.Color.choices,
        required=False,
        widget=forms.CheckboxSelectMultiple,
        help_text="Select the color options that should appear on the storefront.",
    )
    available_materials = forms.MultipleChoiceField(
        choices=Product.Material.choices,
        required=False,
        widget=forms.CheckboxSelectMultiple,
        help_text="Select the material options that should appear on the storefront.",
    )
    available_purchase_options = forms.MultipleChoiceField(
        choices=Product.PurchaseOption.choices,
        required=False,
        widget=forms.CheckboxSelectMultiple,
        help_text="Select purchase options such as Single or Pair for earrings and similar pieces.",
    )

    class Meta:
        model = Product
        fields = "__all__"
        widgets = {
            "variant_price_overrides": forms.Textarea(
                attrs={
                    "rows": 5,
                    "placeholder": (
                        "With piece type:\n"
                        "14k_yellow_gold|single:650\n"
                        "14k_yellow_gold|pair:1200\n\n"
                        "Without piece type:\n"
                        "14k_yellow_gold:650\n"
                        "18k_yellow_gold:720"
                    ),
                }
            ),
            "category_ref": CategoryConfigSelect(),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._selected_category = None
        selected_colors = [
            item.strip()
            for item in (self.instance.available_colors or "").split(",")
            if item.strip()
        ]
        self.fields["available_colors"].initial = selected_colors
        selected_materials = [
            item.strip()
            for item in (self.instance.available_materials or "").split(",")
            if item.strip()
        ]
        self.fields["available_materials"].initial = selected_materials
        selected_purchase_options = [
            item.strip()
            for item in (self.instance.available_purchase_options or "").split(",")
            if item.strip()
        ]
        self.fields["available_purchase_options"].initial = selected_purchase_options
        if self.instance.category_ref_id:
            self.fields["category_ref"].initial = self.instance.category_ref_id
            self._selected_category = self.instance.category_ref
        elif self.is_bound:
            category_ref_id = self.data.get("category_ref")
            if category_ref_id:
                try:
                    self._selected_category = JewelryCategory.objects.get(pk=category_ref_id)
                except (JewelryCategory.DoesNotExist, ValueError, TypeError):
                    self._selected_category = None

        if self._selected_category:
            if self._selected_category.uses_piece_type:
                self.fields["variant_price_overrides"].help_text = (
                    "Use exact material + piece prices, e.g. 14k_yellow_gold|single:650, 14k_yellow_gold|pair:1200."
                )
            else:
                self.fields["variant_price_overrides"].help_text = (
                    "Use one exact price per material, e.g. 14k_yellow_gold:650, 18k_yellow_gold:720."
                )

    def clean_available_colors(self):
        values = self.cleaned_data.get("available_colors", [])
        return ", ".join(values)

    def clean_available_materials(self):
        values = self.cleaned_data.get("available_materials", [])
        return ", ".join(values)

    def clean_available_purchase_options(self):
        values = self.cleaned_data.get("available_purchase_options", [])
        return ", ".join(values)

    def clean(self):
        cleaned_data = super().clean()
        category_ref = cleaned_data.get("category_ref")
        if category_ref:
            cleaned_data["category"] = category_ref.slug

        selected_materials = [
            item.strip()
            for item in (cleaned_data.get("available_materials", "") or "").split(",")
            if item.strip()
        ]
        selected_purchase_options = [
            item.strip()
            for item in (cleaned_data.get("available_purchase_options", "") or "").split(",")
            if item.strip()
        ]
        variant_price_overrides = cleaned_data.get("variant_price_overrides", "") or ""
        override_map = Product._parse_adjustments(variant_price_overrides)
        category_uses_piece_type = bool(category_ref and category_ref.uses_piece_type)

        # Keep data clean when category does not use these options.
        if category_ref and not category_ref.uses_piece_type:
            cleaned_data["available_purchase_options"] = ""
            cleaned_data["purchase_option_price_adjustments"] = ""
            selected_purchase_options = []
        if category_ref and not category_ref.uses_size:
            cleaned_data["available_sizes"] = ""
        if category_ref and not category_ref.uses_carat:
            cleaned_data["available_carats"] = ""

        variant_count = len(selected_materials) * max(len(selected_purchase_options), 1)
        if variant_count <= 1:
            return cleaned_data

        if selected_purchase_options and not category_uses_piece_type:
            self.add_error(
                "available_purchase_options",
                "This category does not use piece type. Disable piece type on this product or enable it in the category settings.",
            )
            return cleaned_data

        if not override_map:
            # Structured variants can be managed in the inline grid, so raw override text is optional.
            return cleaned_data

        if selected_purchase_options and category_uses_piece_type:
            required_keys = {
                f"{material}|{purchase}"
                for material in selected_materials
                for purchase in selected_purchase_options
            }
        else:
            required_keys = set(selected_materials)

        missing = [key for key in sorted(required_keys) if key not in override_map]
        if missing:
            self.add_error(
                "variant_price_overrides",
                "Missing variant prices for: "
                + ", ".join(missing[:8])
                + ("..." if len(missing) > 8 else ""),
            )
        return cleaned_data


@admin.register(JewelryCategory)
class JewelryCategoryAdmin(ModelAdmin):
    list_display = [
        "name",
        "slug",
        "uses_piece_type",
        "uses_size",
        "uses_carat",
        "add_product_link",
        "sort_order",
        "is_active",
    ]
    list_editable = ["uses_piece_type", "uses_size", "uses_carat", "sort_order", "is_active"]
    search_fields = ["name", "slug"]
    prepopulated_fields = {"slug": ("name",)}
    ordering = ["sort_order", "name"]
    save_on_top = True
    fieldsets = [
        (
            "Category Details",
            {
                "fields": ["name", "slug", "sort_order", "is_active"],
            },
        ),
        (
            "Product Form Behavior",
            {
                "description": "These toggles control which variant fields appear on Product add/edit for this category.",
                "fields": ["uses_piece_type", "uses_size", "uses_carat"],
            },
        ),
    ]

    @admin.display(description="Add Product")
    def add_product_link(self, obj):
        url = reverse("admin:store_product_add")
        return format_html(
            '<a href="{}?category_ref={}" style="font-weight:600;">Open Product Form</a>',
            url,
            obj.pk,
        )


@admin.register(Product)
class ProductAdmin(ModelAdmin):
    form = ProductAdminForm
    compressed_fields = True
    warn_unsaved_form = True
    list_filter_submit = True
    list_fullwidth = True
    search_help_text = "Search by product name, slug, or description."
    fieldsets = [
        (
            "Product Details",
            {
                "fields": [
                    "name",
                    "slug",
                    "category_ref",
                    "description",
                ]
            },
        ),
        (
            "Jewelry Specifications",
            {
                "fields": [
                    "available_colors",
                    "available_sizes",
                    "available_materials",
                    "variant_price_overrides",
                    "material_price_adjustments",
                    "available_carats",
                    "available_purchase_options",
                    "purchase_option_price_adjustments",
                    "Clarity",
                ]
            },
        ),
        (
            "Pricing And Inventory",
            {
                "fields": [
                    "price",
                    "stock",
                    "inventory_status",
                ]
            },
        ),
        (
            "Storefront Visibility",
            {
                "fields": [
                    "is_featured",
                    "is_active",
                    "media_count",
                ]
            },
        ),
        (
            "Timestamps",
            {
                "fields": ["created_at", "updated_at"],
            },
        ),
    ]
    list_display = [
        "name",
        "category_name",
        "option_summary",
        "price",
        "stock",
        "inventory_status",
        "media_count",
        "is_featured",
        "is_active",
        "updated_at",
    ]
    list_filter = ["category_ref", "is_featured", "is_active", "updated_at"]
    search_fields = ["name", "slug", "description", "available_materials", "Clarity"]
    ordering = ["-is_featured", "name"]
    list_editable = ["price", "stock", "is_featured", "is_active"]
    prepopulated_fields = {"slug": ("name",)}
    list_per_page = 25
    date_hierarchy = "updated_at"
    save_on_top = True
    inlines = [ProductVariantInline, ProductMediaInline]
    readonly_fields = ["created_at", "updated_at", "media_count", "inventory_status"]

    class Media:
        js = ["store/product-admin.js"]

    def _get_category_for_form(self, request, obj=None):
        if obj and obj.category_ref_id:
            return obj.category_ref
        category_ref_id = request.GET.get("category_ref")
        if not category_ref_id:
            return None
        try:
            return JewelryCategory.objects.get(pk=category_ref_id)
        except (JewelryCategory.DoesNotExist, ValueError, TypeError):
            return None

    def get_fieldsets(self, request, obj=None):
        category = self._get_category_for_form(request, obj)
        specs_fields = [
            "available_colors",
            "available_materials",
            "variant_price_overrides",
            "material_price_adjustments",
        ]
        if category is None or category.uses_size:
            specs_fields.append("available_sizes")
        if category is None or category.uses_carat:
            specs_fields.append("available_carats")
        if category is None or category.uses_piece_type:
            specs_fields.extend(
                [
                    "available_purchase_options",
                    "purchase_option_price_adjustments",
                ]
            )
        specs_fields.append("Clarity")

        return [
            (
                "Product Details",
                {
                    "fields": [
                        "name",
                        "slug",
                        "category_ref",
                        "description",
                    ]
                },
            ),
            ("Jewelry Specifications", {"fields": specs_fields}),
            (
                "Pricing And Inventory",
                {
                    "fields": [
                        "price",
                        "stock",
                        "inventory_status",
                    ]
                },
            ),
            (
                "Storefront Visibility",
                {
                    "fields": [
                        "is_featured",
                        "is_active",
                        "media_count",
                    ]
                },
            ),
            (
                "Timestamps",
                {
                    "fields": ["created_at", "updated_at"],
                },
            ),
        ]

    def get_queryset(self, request):
        return super().get_queryset(request).select_related("category_ref").annotate(_media_count=Count("media_items"))

    @admin.display(description="Category", ordering="category_ref__name")
    def category_name(self, obj):
        return obj.category_ref.name if obj.category_ref else obj.get_category_display()

    @admin.display(description="Media")
    def media_count(self, obj):
        return getattr(obj, "_media_count", 0)

    @admin.display(description="Inventory")
    def inventory_status(self, obj):
        if obj.stock <= 0:
            bg, fg, label = "#fee2e2", "#991b1b", "Out of Stock"
        elif obj.stock < 10:
            bg, fg, label = "#fff7ed", "#c2410c", "Low Stock"
        else:
            bg, fg, label = "#dcfce7", "#166534", "Healthy"
        return format_html(
            '<span style="background:{};color:{};padding:3px 10px;border-radius:999px;font-weight:700;font-size:11px;text-transform:uppercase;letter-spacing:.04em;">{}</span>',
            bg,
            fg,
            label,
        )

    @admin.display(description="Options")
    def option_summary(self, obj):
        parts = []
        if obj.variants.filter(is_active=True).exists():
            parts.append("Variant Matrix")
        if obj.available_colors:
            parts.append("Colors")
        if obj.available_sizes:
            parts.append("Sizes")
        if obj.available_materials:
            parts.append("Materials")
        if obj.available_carats:
            parts.append("Carats")
        if obj.available_purchase_options:
            parts.append("Single/Pair")
        return ", ".join(parts) if parts else "Standard"


@admin.register(ProductMedia)
class ProductMediaAdmin(ModelAdmin):
    compressed_fields = True
    warn_unsaved_form = True
    list_filter_submit = True
    list_display = ["id", "product", "media_type", "color", "is_primary", "sort_order", "created_at"]
    list_filter = ["media_type", "color", "is_primary", "created_at"]
    search_fields = ["product__name", "alt_text"]
    autocomplete_fields = ["product"]
    ordering = ["product__name", "sort_order", "id"]
    readonly_fields = ["created_at"]
    save_on_top = True
    fieldsets = [
        ("Media", {"fields": ["product", "media_type", "color", "file", "alt_text"]}),
        ("Display", {"fields": ["sort_order", "is_primary"]}),
        ("Timestamps", {"fields": ["created_at"]}),
    ]


@admin.register(ProductVariant)
class ProductVariantAdmin(ModelAdmin):
    list_display = ["id", "product", "material", "purchase_option", "price", "stock", "sku", "is_active", "sort_order"]
    list_filter = ["is_active", "material", "purchase_option", "product__category_ref"]
    search_fields = ["product__name", "sku", "material"]
    autocomplete_fields = ["product"]
    list_editable = ["price", "stock", "is_active", "sort_order"]
    ordering = ["product__name", "sort_order", "material", "purchase_option", "id"]
    save_on_top = True


@admin.register(Cart)
class CartAdmin(ModelAdmin):
    list_filter_submit = True
    list_display = ["id", "user", "item_count", "updated_at"]
    search_fields = ["user__username", "user__email"]
    ordering = ["-updated_at"]
    date_hierarchy = "updated_at"

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(_item_count=Count("items"))

    @admin.display(description="Items")
    def item_count(self, obj):
        return getattr(obj, "_item_count", 0)


@admin.register(CartItem)
class CartItemAdmin(ModelAdmin):
    list_filter_submit = True
    list_display = ["id", "cart", "product", "quantity", "line_total"]
    list_filter = ["product__category"]
    search_fields = ["product__name", "cart__user__username"]
    autocomplete_fields = ["cart", "product"]

    @admin.display(description="Line total")
    def line_total(self, obj):
        return f"${obj.product.price * obj.quantity}"


@admin.register(Order)
class OrderAdmin(ModelAdmin):
    compressed_fields = True
    warn_unsaved_form = True
    list_filter_submit = True
    list_fullwidth = True
    search_help_text = "Search by order ID, customer name, email, phone, city, postal code, or payment reference."
    fieldsets = [
        (
            "Order Summary",
            {
                "fields": [
                    "user",
                    "guest_email",
                    "customer_name",
                    "customer_phone",
                    "status",
                    "payment_status",
                    "payment_provider",
                    "payment_reference",
                ]
            },
        ),
        (
            "Amounts",
            {
                "fields": [
                    "subtotal",
                    "discount_amount",
                    "coupon_code_snapshot",
                    "tax_amount",
                    "shipping_amount",
                    "shipping_method",
                    "total",
                ]
            },
        ),
        (
            "Delivery Address",
            {
                "fields": [
                    "address_line_1",
                    "address_line_2",
                    "city",
                    "state",
                    "postal_code",
                    "country",
                ]
            },
        ),
        (
            "Timeline",
            {
                "fields": [
                    "checkout_token",
                    "paid_at",
                    "created_at",
                    "updated_at",
                ]
            },
        ),
    ]
    list_display = [
        "id",
        "customer_display",
        "status_badge",
        "payment_status_badge",
        "payment_provider",
        "shipping_method",
        "total",
        "paid_at",
        "created_at",
    ]
    list_filter = [
        "status",
        "payment_provider",
        "payment_status",
        "shipping_method",
        "created_at",
        "paid_at",
        "country",
        "state",
    ]
    search_fields = [
        "id",
        "user__username",
        "user__email",
        "guest_email",
        "customer_name",
        "customer_phone",
        "city",
        "postal_code",
        "payment_reference",
    ]
    ordering = ["-created_at"]
    date_hierarchy = "created_at"
    inlines = [OrderItemInline]
    actions = ["mark_as_shipped", "mark_as_delivered", "mark_as_refunded"]
    readonly_fields = ["checkout_token", "created_at", "updated_at", "paid_at"]
    autocomplete_fields = ["user"]
    list_select_related = ["user"]
    save_on_top = True

    @admin.display(description="Customer")
    def customer_display(self, obj):
        if obj.customer_name:
            return obj.customer_name
        if obj.user:
            return obj.user.username
        return obj.guest_email or "Guest"

    @admin.display(description="Status", ordering="status")
    def status_badge(self, obj):
        styles = {
            Order.Status.PENDING: ("#fef3c7", "#92400e"),
            Order.Status.PAID: ("#dbeafe", "#1e3a8a"),
            Order.Status.SHIPPED: ("#cffafe", "#155e75"),
            Order.Status.DELIVERED: ("#dcfce7", "#166534"),
            Order.Status.CANCELLED: ("#fee2e2", "#991b1b"),
        }
        bg, fg = styles.get(obj.status, ("#e5e7eb", "#111827"))
        return format_html(
            '<span style="background:{};color:{};padding:3px 10px;border-radius:999px;font-weight:700;font-size:11px;text-transform:uppercase;letter-spacing:.04em;">{}</span>',
            bg,
            fg,
            obj.get_status_display(),
        )

    @admin.display(description="Payment", ordering="payment_status")
    def payment_status_badge(self, obj):
        styles = {
            Order.PaymentStatus.UNPAID: ("#fef3c7", "#92400e"),
            Order.PaymentStatus.PENDING: ("#e0e7ff", "#3730a3"),
            Order.PaymentStatus.PAID: ("#dcfce7", "#166534"),
            Order.PaymentStatus.FAILED: ("#fee2e2", "#991b1b"),
            Order.PaymentStatus.REFUNDED: ("#f3e8ff", "#6b21a8"),
        }
        bg, fg = styles.get(obj.payment_status, ("#e5e7eb", "#111827"))
        return format_html(
            '<span style="background:{};color:{};padding:3px 10px;border-radius:999px;font-weight:700;font-size:11px;text-transform:uppercase;letter-spacing:.04em;">{}</span>',
            bg,
            fg,
            obj.get_payment_status_display(),
        )

    @admin.action(description="Mark selected orders as shipped")
    def mark_as_shipped(self, request, queryset):
        updatable = queryset.exclude(status__in=[Order.Status.DELIVERED, Order.Status.CANCELLED])
        orders = list(updatable)
        updated = updatable.update(status=Order.Status.SHIPPED, updated_at=timezone.now())
        for order in orders:
            order.status = Order.Status.SHIPPED
            send_order_status_email(order)
        self.message_user(request, f"{updated} order(s) marked as shipped.")

    @admin.action(description="Mark selected orders as delivered")
    def mark_as_delivered(self, request, queryset):
        updatable = queryset.exclude(status=Order.Status.CANCELLED)
        orders = list(updatable)
        updated = updatable.update(status=Order.Status.DELIVERED, updated_at=timezone.now())
        for order in orders:
            order.status = Order.Status.DELIVERED
            send_order_status_email(order)
        self.message_user(request, f"{updated} order(s) marked as delivered.")

    @admin.action(description="Mark selected orders as refunded")
    def mark_as_refunded(self, request, queryset):
        now = timezone.now()
        orders = list(queryset)
        updated = queryset.update(
            payment_status=Order.PaymentStatus.REFUNDED,
            status=Order.Status.CANCELLED,
            updated_at=now,
        )
        for order in orders:
            order.payment_status = Order.PaymentStatus.REFUNDED
            order.status = Order.Status.CANCELLED
            send_order_status_email(order)
        self.message_user(request, f"{updated} order(s) marked as refunded.")


@admin.register(OrderItem)
class OrderItemAdmin(ModelAdmin):
    list_filter_submit = True
    list_display = ["id", "order", "product", "quantity", "price", "line_total"]
    list_filter = ["product__category"]
    search_fields = ["order__id", "product__name"]
    autocomplete_fields = ["order", "product"]

    @admin.display(description="Line total")
    def line_total(self, obj):
        return f"${obj.price * obj.quantity}"


@admin.register(TaxRule)
class TaxRuleAdmin(ModelAdmin):
    compressed_fields = True
    warn_unsaved_form = True
    list_filter_submit = True
    fieldsets = [
        ("Location", {"fields": ["country_code", "state_code"]}),
        ("Tax Logic", {"fields": ["rate", "priority", "is_active"]}),
        ("Timestamps", {"fields": ["created_at", "updated_at"]}),
    ]
    list_display = ["country_code", "state_code", "rate", "priority", "is_active", "updated_at"]
    list_filter = ["country_code", "is_active"]
    search_fields = ["country_code", "state_code"]
    ordering = ["priority", "country_code", "state_code"]
    list_editable = ["rate", "priority", "is_active"]
    readonly_fields = ["created_at", "updated_at"]
    save_on_top = True


@admin.register(ShippingRule)
class ShippingRuleAdmin(ModelAdmin):
    compressed_fields = True
    warn_unsaved_form = True
    list_filter_submit = True
    fieldsets = [
        ("Location", {"fields": ["country_code"]}),
        ("Shipping Logic", {"fields": ["min_subtotal", "max_subtotal", "amount", "priority", "is_active"]}),
        ("Timestamps", {"fields": ["created_at", "updated_at"]}),
    ]
    list_display = [
        "country_code",
        "min_subtotal",
        "max_subtotal",
        "amount",
        "priority",
        "is_active",
        "updated_at",
    ]
    list_filter = ["country_code", "is_active"]
    search_fields = ["country_code"]
    ordering = ["priority", "country_code", "-min_subtotal"]
    list_editable = ["amount", "priority", "is_active"]
    readonly_fields = ["created_at", "updated_at"]
    save_on_top = True


@admin.register(Coupon)
class CouponAdmin(ModelAdmin):
    compressed_fields = True
    warn_unsaved_form = True
    list_filter_submit = True
    search_help_text = "Search by coupon code."
    fieldsets = [
        ("Coupon", {"fields": ["code", "discount_type", "amount", "is_active"]}),
        ("Conditions", {"fields": ["min_subtotal", "max_discount", "usage_limit", "used_count"]}),
        ("Schedule", {"fields": ["starts_at", "ends_at"]}),
        ("Timestamps", {"fields": ["created_at", "updated_at"]}),
    ]
    list_display = [
        "code",
        "discount_type",
        "amount",
        "min_subtotal",
        "max_discount",
        "used_count",
        "usage_limit",
        "is_active",
        "starts_at",
        "ends_at",
    ]
    list_filter = ["discount_type", "is_active"]
    search_fields = ["code"]
    ordering = ["code"]
    list_editable = ["is_active"]
    readonly_fields = ["used_count", "created_at", "updated_at"]
    save_on_top = True


admin.site.site_header = "Celestine Elite Admin"
admin.site.site_title = "Celestine Elite Admin"
admin.site.index_title = "Operations Console"
