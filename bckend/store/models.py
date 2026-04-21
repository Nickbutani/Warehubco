from decimal import Decimal, InvalidOperation
import re
import uuid

from django.contrib.auth.models import User
from django.db import models
from django.utils import timezone
from django.utils.text import slugify


class JewelryCategory(models.Model):
    name = models.CharField(max_length=80, unique=True)
    slug = models.SlugField(max_length=90, unique=True, blank=True)
    is_active = models.BooleanField(default=True)
    sort_order = models.PositiveIntegerField(default=0)
    uses_piece_type = models.BooleanField(
        default=False,
        help_text="Enable Single/Pair piece type options for products in this category.",
    )
    uses_size = models.BooleanField(
        default=False,
        help_text="Enable size selection fields for products in this category.",
    )
    uses_carat = models.BooleanField(
        default=False,
        help_text="Enable carat selection fields for products in this category.",
    )

    class Meta:
        ordering = ["sort_order", "name"]
        verbose_name_plural = "Jewelry categories"

    def save(self, *args, **kwargs):
        if not self.slug:
            base_slug = slugify(self.name) or "category"
            candidate = base_slug
            suffix = 1
            while JewelryCategory.objects.exclude(pk=self.pk).filter(slug=candidate).exists():
                suffix += 1
                candidate = f"{base_slug}-{suffix}"
            self.slug = candidate
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class Product(models.Model):
    class Category(models.TextChoices):
        RING = "ring", "Ring"
        BRACELET = "bracelet", "Bracelet"
        NECKLACE = "necklace", "Necklace"
        WATCH = "watch", "Watch"
        OTHER = "other", "Other"

    class Color(models.TextChoices):
        WHITE_GOLD = "white_gold", "White Gold"
        YELLOW_GOLD = "yellow_gold", "Yellow Gold"
        ROSE_GOLD = "rose_gold", "Rose Gold"
        STERLING_SILVER = "sterling_silver", "Sterling Silver"
        SILVER = "silver", "Silver"
        PLATINUM = "platinum", "Platinum"
        WHITE = "white", "White"
        YELLOW = "yellow", "Yellow"
        ROSE = "rose", "Rose"
        BLUE = "blue", "Blue"
        GREEN = "green", "Green"
        BLACK = "black", "Black"
        RED = "red", "Red"
        PURPLE = "purple", "Purple"
        CHAMPAGNE = "champagne", "Champagne"
        TWO_TONE = "two_tone", "Two Tone"
        OTHER = "other", "Other"

    class Material(models.TextChoices):
        YELLOW_GOLD_14K = "14k_yellow_gold", "14K Yellow Gold"
        YELLOW_GOLD_18K = "18k_yellow_gold", "18K Yellow Gold"
        WHITE_GOLD_14K = "14k_white_gold", "14K White Gold"
        WHITE_GOLD_18K = "18k_white_gold", "18K White Gold"
        ROSE_GOLD_14K = "14k_rose_gold", "14K Rose Gold"
        ROSE_GOLD_18K = "18k_rose_gold", "18K Rose Gold"
        STERLING_SILVER = "sterling_silver", "Sterling Silver"
        SILVER_925 = "silver_925", "925 Silver"
        WHITE_GOLD = "white_gold", "White Gold"
        YELLOW_GOLD = "yellow_gold", "Yellow Gold"
        ROSE_GOLD = "rose_gold", "Rose Gold"
        PLATINUM = "platinum", "Platinum"
        STAINLESS_STEEL = "stainless_steel", "Stainless Steel"
        TITANIUM = "titanium", "Titanium"
        OTHER = "other", "Other"

    class PurchaseOption(models.TextChoices):
        SINGLE = "single", "Single"
        PAIR = "pair", "Pair"

    name = models.CharField(max_length=120)
    slug = models.SlugField(max_length=140, unique=True, blank=True)
    category = models.CharField(
        max_length=20,
        choices=Category.choices,
        default=Category.OTHER,
    )
    category_ref = models.ForeignKey(
        JewelryCategory,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="products",
    )
    description = models.TextField(blank=True)
    color = models.CharField(max_length=30, choices=Color.choices, blank=True)
    available_colors = models.CharField(
        max_length=255,
        blank=True,
        help_text="Optional comma-separated color options for frontend selection, e.g. white, yellow, rose.",
    )
    size = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True,
        help_text="Enter a numeric size such as 5, 6.5, 18, or 20 depending on the jewelry type.",
    )
    available_sizes = models.CharField(
        max_length=255,
        blank=True,
        help_text="Optional comma-separated size options for frontend selection, e.g. 5, 6, 6.5, 7.",
    )
    material = models.CharField(max_length=100, choices=Material.choices, blank=True)
    available_materials = models.CharField(
        max_length=255,
        blank=True,
        help_text="Select the material choices customers can buy on the storefront.",
    )
    material_price_adjustments = models.CharField(
        max_length=255,
        blank=True,
        help_text="Optional comma-separated material price adjustments, e.g. white_gold:120, rose_gold:90.",
    )
    variant_price_overrides = models.TextField(
        blank=True,
        help_text="Exact prices: with piece type use material|piece:price (18k_yellow_gold|single:700), without piece type use material:price (18k_yellow_gold:700).",
    )
    Carat = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True,
        help_text="Enter the stone weight in carats, for example 0.50, 1.00, or 2.25.",
    )
    available_carats = models.CharField(
        max_length=255,
        blank=True,
        help_text="Optional comma-separated carat options for frontend selection, e.g. 0.50, 1.00, 2.00.",
    )
    available_purchase_options = models.CharField(
        max_length=120,
        blank=True,
        help_text="Optional purchase options for storefront selection, e.g. single, pair.",
    )
    purchase_option_price_adjustments = models.CharField(
        max_length=120,
        blank=True,
        help_text="Optional comma-separated purchase option price adjustments, e.g. single:0, pair:150.",
    )
    Clarity = models.CharField(max_length=50, blank=True)
    image_url = models.CharField(max_length=300, blank=True)
    video_url = models.CharField(max_length=300, blank=True)
    
    price = models.DecimalField(max_digits=10, decimal_places=2)
    stock = models.PositiveIntegerField(default=0)
    
    is_featured = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(default=timezone.now, editable=False)
    updated_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-is_featured", "name"]

    def save(self, *args, **kwargs):
        # Guard against blank strings being persisted into nullable DecimalFields.
        if self.size == "":
            self.size = None
        if self.Carat == "":
            self.Carat = None
        if not self.slug:
            base_slug = slugify(self.name) or "product"
            candidate = base_slug
            suffix = 1
            while Product.objects.exclude(pk=self.pk).filter(slug=candidate).exists():
                suffix += 1
                candidate = f"{base_slug}-{suffix}"
            self.slug = candidate
        self.updated_at = timezone.now()
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name

    @staticmethod
    def _parse_adjustments(raw_value):
        adjustments = {}
        for entry in re.split(r"[,\n;]+", raw_value or ""):
            item = entry.strip()
            if not item or ":" not in item:
                continue
            key, amount = item.split(":", 1)
            key = key.strip()
            amount = amount.strip()
            if not key or not amount:
                continue
            try:
                adjustments[key] = Decimal(amount).quantize(Decimal("0.01"))
            except (InvalidOperation, ValueError):
                continue
        return adjustments

    def get_material_price_adjustments(self):
        return self._parse_adjustments(self.material_price_adjustments)

    def get_purchase_option_price_adjustments(self):
        return self._parse_adjustments(self.purchase_option_price_adjustments)

    def get_variant_price_overrides(self):
        overrides = self._parse_adjustments(self.variant_price_overrides)
        for variant in self.variants.filter(is_active=True):
            key = variant.material
            if variant.purchase_option:
                key = f"{key}|{variant.purchase_option}"
            overrides[key] = variant.price
        return overrides

    def get_matching_variant(self, *, material="", purchase_option=""):
        material = (material or "").strip()
        purchase_option = (purchase_option or "").strip()
        if not material:
            return None

        variant = (
            self.variants.filter(
                is_active=True,
                material=material,
                purchase_option=purchase_option,
            )
            .order_by("sort_order", "id")
            .first()
        )
        if variant:
            return variant

        if purchase_option:
            return (
                self.variants.filter(
                    is_active=True,
                    material=material,
                    purchase_option="",
                )
                .order_by("sort_order", "id")
                .first()
            )
        return None

    def get_configured_price(self, *, material="", purchase_option=""):
        material = (material or "").strip()
        purchase_option = (purchase_option or "").strip()
        variant = self.get_matching_variant(material=material, purchase_option=purchase_option)
        if variant:
            return max(variant.price, Decimal("0.00")).quantize(Decimal("0.01"))
        variant_overrides = self.get_variant_price_overrides()

        if variant_overrides:
            override_price = None
            if material and purchase_option:
                override_price = variant_overrides.get(f"{material}|{purchase_option}")
            if override_price is None and material:
                override_price = variant_overrides.get(material)
            if override_price is not None:
                return max(override_price, Decimal("0.00")).quantize(Decimal("0.01"))

            if material and purchase_option:
                return max(Decimal(self.price), Decimal("0.00")).quantize(Decimal("0.01"))

        total = Decimal(self.price).quantize(Decimal("0.01"))
        if material:
            total += self.get_material_price_adjustments().get(material, Decimal("0.00"))
        if purchase_option:
            total += self.get_purchase_option_price_adjustments().get(
                purchase_option, Decimal("0.00")
            )
        return max(total, Decimal("0.00")).quantize(Decimal("0.01"))

    def get_configured_stock(self, *, material="", purchase_option=""):
        variant = self.get_matching_variant(material=material, purchase_option=purchase_option)
        if variant:
            return variant.stock
        return self.stock

    def sync_stock_from_variants(self):
        variant_total = self.variants.filter(is_active=True).aggregate(total=models.Sum("stock")).get("total")
        if variant_total is None:
            return
        if self.stock != variant_total:
            self.stock = variant_total
            self.save(update_fields=["stock", "updated_at"])


class ProductVariant(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="variants")
    material = models.CharField(max_length=100, choices=Product.Material.choices)
    purchase_option = models.CharField(max_length=20, choices=Product.PurchaseOption.choices, blank=True)
    price = models.DecimalField(max_digits=10, decimal_places=2)
    stock = models.PositiveIntegerField(default=0)
    sku = models.CharField(max_length=80, blank=True)
    is_active = models.BooleanField(default=True)
    sort_order = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["sort_order", "material", "purchase_option", "id"]
        unique_together = ("product", "material", "purchase_option")

    def __str__(self):
        suffix = f" / {self.purchase_option}" if self.purchase_option else ""
        return f"{self.product.name} - {self.material}{suffix}"

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        self.product.sync_stock_from_variants()

    def delete(self, *args, **kwargs):
        product = self.product
        super().delete(*args, **kwargs)
        product.sync_stock_from_variants()


class ProductMedia(models.Model):
    class MediaType(models.TextChoices):
        IMAGE = "image", "Image"
        VIDEO = "video", "Video"

    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="media_items")
    media_type = models.CharField(max_length=10, choices=MediaType.choices, default=MediaType.IMAGE)
    color = models.CharField(max_length=30, choices=Product.Color.choices, blank=True)
    file = models.FileField(upload_to="products/media/")
    alt_text = models.CharField(max_length=160, blank=True)
    sort_order = models.PositiveIntegerField(default=0)
    is_primary = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["sort_order", "id"]

    def __str__(self):
        return f"{self.product.name} - {self.media_type}"


class Cart(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="cart")
    updated_at = models.DateTimeField(default=timezone.now)

    def __str__(self):
        return f"Cart - {self.user.username}"


class CartItem(models.Model):
    cart = models.ForeignKey(Cart, on_delete=models.CASCADE, related_name="items")
    product = models.ForeignKey(Product, on_delete=models.CASCADE)
    quantity = models.PositiveIntegerField(default=1)

    class Meta:
        unique_together = ("cart", "product")

    def __str__(self):
        return f"{self.product.name} x{self.quantity}"


class Order(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        PAID = "paid", "Paid"
        SHIPPED = "shipped", "Shipped"
        DELIVERED = "delivered", "Delivered"
        CANCELLED = "cancelled", "Cancelled"

    class PaymentProvider(models.TextChoices):
        STRIPE = "stripe", "Stripe"
        PAYPAL = "paypal", "PayPal"
        COD = "cod", "Cash on Delivery"
        MANUAL = "manual", "Manual"

    class PaymentStatus(models.TextChoices):
        UNPAID = "unpaid", "Unpaid"
        PENDING = "pending", "Pending"
        PAID = "paid", "Paid"
        FAILED = "failed", "Failed"
        REFUNDED = "refunded", "Refunded"

    class ShippingMethod(models.TextChoices):
        STANDARD = "standard", "Standard"
        EXPRESS = "express", "Express"
        PRIORITY = "priority", "Priority"

    user = models.ForeignKey(User, on_delete=models.SET_NULL, related_name="orders", null=True, blank=True)
    guest_email = models.EmailField(blank=True)
    checkout_token = models.CharField(max_length=64, default=uuid.uuid4, editable=False, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    subtotal = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))
    tax_amount = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))
    shipping_amount = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))
    discount_amount = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))
    coupon_code_snapshot = models.CharField(max_length=50, blank=True)
    shipping_method = models.CharField(
        max_length=20,
        choices=ShippingMethod.choices,
        default=ShippingMethod.STANDARD,
    )
    total = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    payment_provider = models.CharField(
        max_length=20,
        choices=PaymentProvider.choices,
        default=PaymentProvider.STRIPE,
    )
    payment_status = models.CharField(
        max_length=20,
        choices=PaymentStatus.choices,
        default=PaymentStatus.UNPAID,
    )
    payment_reference = models.CharField(max_length=120, blank=True)
    paid_at = models.DateTimeField(null=True, blank=True)
    customer_name = models.CharField(max_length=120, blank=True)
    customer_phone = models.CharField(max_length=30, blank=True)
    address_line_1 = models.CharField(max_length=200, blank=True)
    address_line_2 = models.CharField(max_length=200, blank=True)
    city = models.CharField(max_length=80, blank=True)
    state = models.CharField(max_length=80, blank=True)
    postal_code = models.CharField(max_length=20, blank=True)
    country = models.CharField(max_length=80, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        owner = self.user.username if self.user else (self.guest_email or "guest")
        return f"Order {self.id} - {owner}"


class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="items")
    product = models.ForeignKey(Product, on_delete=models.CASCADE)
    quantity = models.PositiveIntegerField(default=1)
    price = models.DecimalField(max_digits=10, decimal_places=2)
    selected_color = models.CharField(max_length=50, blank=True)
    selected_size = models.CharField(max_length=50, blank=True)
    selected_material = models.CharField(max_length=100, blank=True)
    selected_carat = models.CharField(max_length=50, blank=True)
    selected_purchase_type = models.CharField(max_length=20, blank=True)

    def __str__(self):
        return f"{self.product.name} x{self.quantity}"


class TaxRule(models.Model):
    country_code = models.CharField(max_length=2, default="US", help_text="Use ISO country code, e.g. US, CA, GB.")
    state_code = models.CharField(max_length=10, blank=True, help_text="Optional state/province code, e.g. CA, NY.")
    rate = models.DecimalField(max_digits=6, decimal_places=4, help_text="Tax rate as decimal, e.g. 0.0825.")
    is_active = models.BooleanField(default=True)
    priority = models.PositiveIntegerField(default=100, help_text="Lower number applies first.")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["priority", "country_code", "state_code"]
        unique_together = ("country_code", "state_code")

    def save(self, *args, **kwargs):
        self.country_code = (self.country_code or "").strip().upper()
        self.state_code = (self.state_code or "").strip().upper()
        super().save(*args, **kwargs)

    def __str__(self):
        location = self.country_code if not self.state_code else f"{self.country_code}-{self.state_code}"
        return f"{location}: {self.rate}"


class ShippingRule(models.Model):
    country_code = models.CharField(
        max_length=2,
        default="US",
        help_text="Use ISO country code. Use WW for worldwide fallback.",
    )
    min_subtotal = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))
    max_subtotal = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
        help_text="Leave blank for no upper limit.",
    )
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    is_active = models.BooleanField(default=True)
    priority = models.PositiveIntegerField(default=100, help_text="Lower number applies first.")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["priority", "country_code", "-min_subtotal"]

    def save(self, *args, **kwargs):
        self.country_code = (self.country_code or "").strip().upper()
        super().save(*args, **kwargs)

    def __str__(self):
        upper = "INF" if self.max_subtotal is None else f"{self.max_subtotal}"
        return f"{self.country_code}: {self.min_subtotal} - {upper} => {self.amount}"


class Coupon(models.Model):
    class DiscountType(models.TextChoices):
        PERCENT = "percent", "Percent"
        FIXED = "fixed", "Fixed Amount"

    code = models.CharField(max_length=50, unique=True)
    discount_type = models.CharField(max_length=10, choices=DiscountType.choices, default=DiscountType.PERCENT)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    min_subtotal = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))
    max_discount = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    is_active = models.BooleanField(default=True)
    starts_at = models.DateTimeField(null=True, blank=True)
    ends_at = models.DateTimeField(null=True, blank=True)
    usage_limit = models.PositiveIntegerField(null=True, blank=True)
    used_count = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["code"]

    def save(self, *args, **kwargs):
        self.code = (self.code or "").strip().upper()
        super().save(*args, **kwargs)

    def __str__(self):
        return self.code
