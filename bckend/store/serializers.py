from decimal import Decimal

from django.contrib.auth.models import User
from django.db import transaction
from rest_framework import serializers

from .models import CartItem, Order, OrderItem, Product, ProductMedia
from .coupons import resolve_coupon_discount
from .pricing import calculate_order_totals


class ProductSerializer(serializers.ModelSerializer):
    media_gallery = serializers.SerializerMethodField()
    category_name = serializers.SerializerMethodField()
    category_slug = serializers.SerializerMethodField()
    available_color_options = serializers.SerializerMethodField()
    available_size_options = serializers.SerializerMethodField()
    available_material_options = serializers.SerializerMethodField()
    available_carat_options = serializers.SerializerMethodField()
    available_purchase_type_options = serializers.SerializerMethodField()
    material_price_adjustment_map = serializers.SerializerMethodField()
    purchase_option_price_adjustment_map = serializers.SerializerMethodField()
    variant_price_override_map = serializers.SerializerMethodField()

    class Meta:
        model = Product
        fields = [
            "id",
            "name",
            "slug",
            "category",
            "category_name",
            "category_slug",
            "description",
            "available_colors",
            "available_color_options",
            "available_sizes",
            "available_size_options",
            "available_materials",
            "available_material_options",
            "material_price_adjustments",
            "material_price_adjustment_map",
            "variant_price_overrides",
            "variant_price_override_map",
            "available_carats",
            "available_carat_options",
            "available_purchase_options",
            "available_purchase_type_options",
            "purchase_option_price_adjustments",
            "purchase_option_price_adjustment_map",
            "Clarity",
            "image_url",
            "video_url",
            "media_gallery",
            "price",
            "stock",
            "is_featured",
            "is_active",
            "created_at",
            "updated_at",
        ]

    def _split_options(self, raw_value):
        return [item.strip() for item in (raw_value or "").split(",") if item.strip()]

    def get_category_name(self, obj):
        if obj.category_ref:
            return obj.category_ref.name
        return obj.get_category_display()

    def get_category_slug(self, obj):
        if obj.category_ref:
            return obj.category_ref.slug
        return obj.category

    def get_available_color_options(self, obj):
        return self._split_options(obj.available_colors)

    def get_available_size_options(self, obj):
        return self._split_options(obj.available_sizes)

    def get_available_material_options(self, obj):
        return self._split_options(obj.available_materials)

    def get_available_carat_options(self, obj):
        return self._split_options(obj.available_carats)

    def get_available_purchase_type_options(self, obj):
        return self._split_options(obj.available_purchase_options)

    def get_material_price_adjustment_map(self, obj):
        return {key: str(value) for key, value in obj.get_material_price_adjustments().items()}

    def get_purchase_option_price_adjustment_map(self, obj):
        return {
            key: str(value)
            for key, value in obj.get_purchase_option_price_adjustments().items()
        }

    def get_variant_price_override_map(self, obj):
        return {key: str(value) for key, value in obj.get_variant_price_overrides().items()}

    def get_media_gallery(self, obj):
        request = self.context.get("request")
        items = []

        for media in obj.media_items.all():
            if not media.file:
                continue
            url = media.file.url
            if request is not None:
                url = request.build_absolute_uri(url)
            items.append(
                {
                    "id": media.id,
                    "media_type": media.media_type,
                    "url": url,
                    "alt_text": media.alt_text,
                    "color": media.color,
                    "sort_order": media.sort_order,
                    "is_primary": media.is_primary,
                }
            )

        if not items:
            if obj.image_url:
                items.append(
                    {
                        "id": 0,
                        "media_type": "image",
                        "url": obj.image_url,
                        "alt_text": obj.name,
                        "color": "",
                        "sort_order": 0,
                        "is_primary": True,
                    }
                )
            if obj.video_url:
                items.append(
                    {
                        "id": -1,
                        "media_type": "video",
                        "url": obj.video_url,
                        "alt_text": obj.name,
                        "color": "",
                        "sort_order": 1,
                        "is_primary": False,
                    }
                )
        return items


class CartItemSerializer(serializers.ModelSerializer):
    product = ProductSerializer(read_only=True)
    product_id = serializers.PrimaryKeyRelatedField(
        source="product",
        queryset=Product.objects.filter(is_active=True),
        write_only=True,
    )

    class Meta:
        model = CartItem
        fields = ["id", "product", "product_id", "quantity"]


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ["id", "username", "email"]


class ProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ["id", "username", "email", "first_name", "last_name"]

    def validate_username(self, value):
        user = self.instance
        if User.objects.exclude(pk=user.pk).filter(username=value).exists():
            raise serializers.ValidationError("This username is already taken.")
        return value

    def validate_email(self, value):
        user = self.instance
        if value and User.objects.exclude(pk=user.pk).filter(email=value).exists():
            raise serializers.ValidationError("This email is already in use.")
        return value


class ChangePasswordSerializer(serializers.Serializer):
    current_password = serializers.CharField(write_only=True)
    new_password = serializers.CharField(write_only=True, min_length=8)
    confirm_password = serializers.CharField(write_only=True)

    def validate(self, attrs):
        user = self.context["request"].user
        current_password = attrs.get("current_password")
        new_password = attrs.get("new_password")
        confirm_password = attrs.get("confirm_password")

        if not user.check_password(current_password):
            raise serializers.ValidationError({"current_password": "Current password is incorrect."})
        if new_password != confirm_password:
            raise serializers.ValidationError({"confirm_password": "Passwords do not match."})
        if current_password == new_password:
            raise serializers.ValidationError(
                {"new_password": "New password must be different from current password."}
            )
        return attrs


class OrderItemSerializer(serializers.ModelSerializer):
    product = ProductSerializer(read_only=True)

    class Meta:
        model = OrderItem
        fields = [
            "id",
            "product",
            "quantity",
            "price",
            "selected_color",
            "selected_size",
            "selected_material",
            "selected_carat",
            "selected_purchase_type",
        ]


class OrderSerializer(serializers.ModelSerializer):
    items = OrderItemSerializer(many=True, read_only=True)
    item_data = serializers.ListField(write_only=True, required=False)
    payment_provider = serializers.ChoiceField(
        choices=Order.PaymentProvider.choices,
        required=False,
        default=Order.PaymentProvider.STRIPE,
    )
    shipping_method = serializers.ChoiceField(
        choices=Order.ShippingMethod.choices,
        required=False,
        default=Order.ShippingMethod.STANDARD,
    )
    coupon_code = serializers.CharField(write_only=True, required=False, allow_blank=True)

    class Meta:
        model = Order
        fields = [
            "id",
            "checkout_token",
            "guest_email",
            "items",
            "item_data",
            "subtotal",
            "tax_amount",
            "shipping_amount",
            "discount_amount",
            "coupon_code_snapshot",
            "total",
            "status",
            "payment_provider",
            "shipping_method",
            "coupon_code",
            "payment_status",
            "payment_reference",
            "paid_at",
            "customer_name",
            "customer_phone",
            "address_line_1",
            "address_line_2",
            "city",
            "state",
            "postal_code",
            "country",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "checkout_token",
            "subtotal",
            "tax_amount",
            "shipping_amount",
            "discount_amount",
            "coupon_code_snapshot",
            "total",
            "created_at",
            "updated_at",
            "payment_status",
            "payment_reference",
            "paid_at",
        ]

    def create(self, validated_data):
        item_data = validated_data.pop("item_data", [])
        request = self.context["request"]
        user = request.user if request.user.is_authenticated else None
        payment_provider = validated_data.pop(
            "payment_provider",
            Order.PaymentProvider.STRIPE,
        )
        shipping_method = validated_data.get("shipping_method", Order.ShippingMethod.STANDARD)
        guest_email = validated_data.get("guest_email", "").strip()
        coupon_code = validated_data.pop("coupon_code", "").strip()

        if user is None and not guest_email:
            raise serializers.ValidationError({"guest_email": "Email is required for guest checkout."})

        with transaction.atomic():
            order = Order.objects.create(
                user=user,
                payment_provider=payment_provider,
                payment_status=Order.PaymentStatus.UNPAID,
                **validated_data,
            )

            running_total = Decimal("0.00")
            for item in item_data:
                product = Product.objects.select_for_update().get(id=item["product_id"], is_active=True)
                quantity = int(item.get("quantity", 1))
                quantity = max(quantity, 1)
                selected_color = (item.get("selected_color") or "").strip()
                selected_size = (item.get("selected_size") or "").strip()
                selected_material = (item.get("selected_material") or "").strip()
                selected_carat = (item.get("selected_carat") or "").strip()
                selected_purchase_type = (item.get("selected_purchase_type") or "").strip()

                matched_variant = product.get_matching_variant(
                    material=selected_material,
                    purchase_option=selected_purchase_type,
                )
                available_stock = matched_variant.stock if matched_variant else product.stock
                if available_stock < quantity:
                    raise serializers.ValidationError(
                        {"item_data": f"Insufficient stock for {product.name}."}
                    )

                unit_price = product.get_configured_price(
                    material=selected_material,
                    purchase_option=selected_purchase_type,
                )
                line_total = unit_price * quantity
                running_total += line_total

                OrderItem.objects.create(
                    order=order,
                    product=product,
                    quantity=quantity,
                    price=unit_price,
                    selected_color=selected_color,
                    selected_size=selected_size,
                    selected_material=selected_material,
                    selected_carat=selected_carat,
                    selected_purchase_type=selected_purchase_type,
                )

                if matched_variant:
                    matched_variant.stock -= quantity
                    matched_variant.save(update_fields=["stock", "updated_at"])
                else:
                    product.stock -= quantity
                    product.save(update_fields=["stock", "updated_at"])

            coupon, discount_amount, coupon_error = resolve_coupon_discount(coupon_code, running_total)
            if coupon_code and coupon_error:
                raise serializers.ValidationError({"coupon_code": coupon_error})

            totals = calculate_order_totals(
                subtotal=running_total,
                country=validated_data.get("country", ""),
                state=validated_data.get("state", ""),
                shipping_method=shipping_method,
                discount_amount=discount_amount,
            )

            order.subtotal = running_total
            order.tax_amount = totals["tax_amount"]
            order.shipping_amount = totals["shipping_amount"]
            order.discount_amount = totals["discount_amount"]
            order.coupon_code_snapshot = coupon.code if coupon else ""
            order.shipping_method = totals["shipping_method"]
            order.total = totals["total"]
            order.save(
                update_fields=[
                    "subtotal",
                    "tax_amount",
                    "shipping_amount",
                    "discount_amount",
                    "coupon_code_snapshot",
                    "shipping_method",
                    "total",
                    "updated_at",
                ]
            )
            if coupon:
                coupon.used_count += 1
                coupon.save(update_fields=["used_count", "updated_at"])
        return order


class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True)
    password2 = serializers.CharField(write_only=True)

    class Meta:
        model = User
        fields = ["username", "email", "password", "password2"]

    def validate(self, data):
        if data["password"] != data["password2"]:
            raise serializers.ValidationError({"password": "Passwords do not match."})
        return data

    def create(self, validated_data):
        validated_data.pop("password2")
        user = User.objects.create_user(
            username=validated_data["username"],
            email=validated_data["email"],
            password=validated_data["password"],
        )
        return user
