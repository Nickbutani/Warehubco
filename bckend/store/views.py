from decimal import Decimal
import re

import requests
import stripe
import jwt
from django.conf import settings
from rest_framework import generics, serializers, status
from rest_framework.permissions import AllowAny, IsAuthenticated, IsAuthenticatedOrReadOnly
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken
from jwt import PyJWKClient

from django.contrib.auth.models import User
from django.utils import timezone

from .coupons import resolve_coupon_discount
from .models import Cart, CartItem, Order, Product
from .notifications import send_contact_message_email, send_payment_confirmation_email
from .pricing import calculate_order_totals, get_shipping_options
from .serializers import (
    CartItemSerializer,
    ChangePasswordSerializer,
    OrderSerializer,
    ProductSerializer,
    ProfileSerializer,
    RegisterSerializer,
)


def _issue_jwt_for_user(user):
    refresh = RefreshToken.for_user(user)
    return {"refresh": str(refresh), "access": str(refresh.access_token)}


def _sanitize_username(value: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9_]", "", (value or "").replace("-", "_"))
    cleaned = cleaned.lower().strip("_")
    return cleaned or "user"


def _unique_username(base: str) -> str:
    candidate = _sanitize_username(base)[:140]
    if not User.objects.filter(username=candidate).exists():
        return candidate

    suffix = 2
    while True:
        next_candidate = f"{candidate[:130]}_{suffix}"
        if not User.objects.filter(username=next_candidate).exists():
            return next_candidate
        suffix += 1


def _get_or_create_social_user(*, provider: str, sub: str, email: str, first_name: str, last_name: str, full_name: str):
    email = (email or "").strip().lower()
    user = None

    if email:
        user = User.objects.filter(email__iexact=email).first()

    provider_username = _sanitize_username(f"{provider}_{sub}")[:150]
    if user is None and provider_username:
        user = User.objects.filter(username=provider_username).first()

    if user is None:
        username = provider_username if provider_username and not User.objects.filter(username=provider_username).exists() else _unique_username(email.split("@")[0] if email else f"{provider}_{sub}")
        user = User.objects.create(
            username=username,
            email=email,
            first_name=(first_name or "").strip(),
            last_name=(last_name or "").strip(),
        )
        user.set_unusable_password()
        user.save(update_fields=["password"])
        return user

    update_fields = []
    if email and not user.email:
        user.email = email
        update_fields.append("email")
    if first_name and not user.first_name:
        user.first_name = first_name.strip()
        update_fields.append("first_name")
    if last_name and not user.last_name:
        user.last_name = last_name.strip()
        update_fields.append("last_name")
    if not user.first_name and not user.last_name and full_name:
        name_parts = full_name.strip().split(" ", 1)
        user.first_name = name_parts[0]
        if len(name_parts) > 1:
            user.last_name = name_parts[1]
        update_fields.extend(["first_name", "last_name"])
    if update_fields:
        user.save(update_fields=update_fields)
    return user


class ProductList(generics.ListCreateAPIView):
    serializer_class = ProductSerializer
    permission_classes = [IsAuthenticatedOrReadOnly]

    def get_queryset(self):
        queryset = Product.objects.filter(is_active=True).prefetch_related("media_items")

        category = self.request.query_params.get("category")
        featured = self.request.query_params.get("featured")

        if category:
            queryset = queryset.filter(category=category.lower())

        if featured is not None:
            if featured.lower() in ("1", "true", "yes"):
                queryset = queryset.filter(is_featured=True)
            if featured.lower() in ("0", "false", "no"):
                queryset = queryset.filter(is_featured=False)

        return queryset.order_by("-is_featured", "name")


class ProductDetail(generics.RetrieveUpdateDestroyAPIView):
    queryset = Product.objects.all()
    serializer_class = ProductSerializer
    permission_classes = [IsAuthenticatedOrReadOnly]
    lookup_field = "pk"


class ProductBySlugDetail(generics.RetrieveAPIView):
    serializer_class = ProductSerializer
    permission_classes = [IsAuthenticatedOrReadOnly]
    lookup_field = "slug"

    def get_queryset(self):
        return Product.objects.filter(is_active=True).prefetch_related("media_items")


class CartItemList(generics.ListCreateAPIView):
    serializer_class = CartItemSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        cart, _ = Cart.objects.get_or_create(user=self.request.user)
        return cart.items.select_related("product").all()

    def perform_create(self, serializer):
        cart, _ = Cart.objects.get_or_create(user=self.request.user)
        product = serializer.validated_data["product"]
        quantity = serializer.validated_data.get("quantity", 1)

        existing = CartItem.objects.filter(cart=cart, product=product).first()
        if existing:
            existing.quantity += quantity
            existing.save(update_fields=["quantity"])
        else:
            serializer.save(cart=cart)


class CartItemDetail(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = CartItemSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        cart, _ = Cart.objects.get_or_create(user=self.request.user)
        return cart.items.select_related("product").all()


class ClearCartView(generics.DestroyAPIView):
    permission_classes = [IsAuthenticated]

    def delete(self, request, *args, **kwargs):
        cart, _ = Cart.objects.get_or_create(user=request.user)
        cart.items.all().delete()
        return Response(status=204)


class OrderListCreateView(generics.ListCreateAPIView):
    serializer_class = OrderSerializer
    permission_classes = [AllowAny]

    def get_queryset(self):
        if not self.request.user.is_authenticated:
            return Order.objects.none()
        return Order.objects.filter(user=self.request.user).prefetch_related("items__product")

    def list(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return Response({"detail": "Authentication required."}, status=status.HTTP_401_UNAUTHORIZED)
        return super().list(request, *args, **kwargs)

    def perform_create(self, serializer):
        serializer.save()


class OrderPricingQuoteView(APIView):
    permission_classes = [AllowAny]

    class InputSerializer(serializers.Serializer):
        item_data = serializers.ListField(child=serializers.DictField(), required=True)
        country = serializers.CharField(required=False, allow_blank=True)
        state = serializers.CharField(required=False, allow_blank=True)
        coupon_code = serializers.CharField(required=False, allow_blank=True)
        shipping_method = serializers.ChoiceField(
            choices=Order.ShippingMethod.choices,
            required=False,
            default=Order.ShippingMethod.STANDARD,
        )

    def post(self, request, *args, **kwargs):
        serializer = self.InputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        item_data = serializer.validated_data["item_data"]
        country = serializer.validated_data.get("country", "")
        state = serializer.validated_data.get("state", "")
        coupon_code = serializer.validated_data.get("coupon_code", "")
        shipping_method = serializer.validated_data.get("shipping_method", Order.ShippingMethod.STANDARD)

        if not item_data:
            return Response(
                {
                    "subtotal": "0.00",
                    "discount_amount": "0.00",
                    "discounted_subtotal": "0.00",
                    "coupon_code": "",
                    "tax_rate": "0.0000",
                    "tax_amount": "0.00",
                    "shipping_amount": "0.00",
                    "shipping_method": "standard",
                    "shipping_options": [],
                    "total": "0.00",
                },
                status=status.HTTP_200_OK,
            )

        product_ids = []
        normalized_items = []
        for entry in item_data:
            product_id = entry.get("product_id")
            quantity = entry.get("quantity", 1)
            try:
                pid = int(product_id)
                qty = max(int(quantity), 1)
            except (TypeError, ValueError):
                return Response({"detail": "Invalid product_id or quantity."}, status=status.HTTP_400_BAD_REQUEST)

            product_ids.append(pid)
            normalized_items.append(
                (
                    pid,
                    qty,
                    (entry.get("selected_material") or "").strip(),
                    (entry.get("selected_purchase_type") or "").strip(),
                )
            )

        products = Product.objects.filter(id__in=product_ids, is_active=True)
        product_map = {product.id: product for product in products}

        subtotal = Decimal("0.00")
        for product_id, quantity, selected_material, selected_purchase_type in normalized_items:
            product = product_map.get(product_id)
            if not product:
                return Response({"detail": f"Product {product_id} not found."}, status=status.HTTP_400_BAD_REQUEST)
            subtotal += product.get_configured_price(
                material=selected_material,
                purchase_option=selected_purchase_type,
            ) * quantity

        coupon, discount_amount, coupon_error = resolve_coupon_discount(coupon_code, subtotal)
        if coupon_code and coupon_error:
            return Response({"detail": coupon_error}, status=status.HTTP_400_BAD_REQUEST)

        totals = calculate_order_totals(
            subtotal=subtotal,
            country=country,
            state=state,
            shipping_method=shipping_method,
            discount_amount=discount_amount,
        )
        shipping_options = get_shipping_options(subtotal=subtotal, country=country)

        return Response(
            {
                "subtotal": str(subtotal.quantize(Decimal("0.01"))),
                "discount_amount": str(totals["discount_amount"]),
                "discounted_subtotal": str(totals["discounted_subtotal"]),
                "coupon_code": coupon.code if coupon else "",
                "tax_rate": str(totals["tax_rate"]),
                "tax_amount": str(totals["tax_amount"]),
                "shipping_amount": str(totals["shipping_amount"]),
                "shipping_method": str(totals["shipping_method"]),
                "shipping_options": [
                    {
                        "key": option["key"],
                        "label": option["label"],
                        "amount": str(option["amount"]),
                    }
                    for option in shipping_options
                ],
                "total": str(totals["total"]),
            },
            status=status.HTTP_200_OK,
        )


class OrderDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = OrderSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Order.objects.filter(user=self.request.user).prefetch_related("items__product")


class ConfirmOrderPaymentView(APIView):
    permission_classes = [AllowAny]

    class InputSerializer(serializers.Serializer):
        checkout_token = serializers.CharField(required=False, allow_blank=True)
        payment_reference = serializers.CharField(required=False, allow_blank=True)
        payment_status = serializers.ChoiceField(
            choices=Order.PaymentStatus.choices,
            required=False,
            default=Order.PaymentStatus.PAID,
        )

    def patch(self, request, *args, **kwargs):
        serializer = self.InputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        order_id = kwargs.get("pk")
        checkout_token = serializer.validated_data.get("checkout_token", "").strip()

        if request.user.is_authenticated:
            order = Order.objects.filter(user=request.user, pk=order_id).first()
        else:
            if not checkout_token:
                return Response({"detail": "Checkout token is required."}, status=status.HTTP_400_BAD_REQUEST)
            order = Order.objects.filter(pk=order_id, checkout_token=checkout_token, user__isnull=True).first()

        if not order:
            return Response({"detail": "Order not found."}, status=status.HTTP_404_NOT_FOUND)

        payment_status = serializer.validated_data["payment_status"]
        payment_reference = serializer.validated_data.get("payment_reference", "").strip()
        was_paid = order.payment_status == Order.PaymentStatus.PAID

        order.payment_status = payment_status
        if payment_reference:
            order.payment_reference = payment_reference

        if payment_status == Order.PaymentStatus.PAID:
            order.status = Order.Status.PAID
            order.paid_at = timezone.now()
        elif payment_status == Order.PaymentStatus.FAILED:
            order.status = Order.Status.CANCELLED
            order.paid_at = None

        order.save(update_fields=["payment_status", "payment_reference", "status", "paid_at", "updated_at"])
        if payment_status == Order.PaymentStatus.PAID and not was_paid:
            send_payment_confirmation_email(order)
        return Response(OrderSerializer(order, context={"request": request}).data, status=status.HTTP_200_OK)


class CreateStripeCheckoutSessionView(APIView):
    permission_classes = [IsAuthenticated]

    class InputSerializer(serializers.Serializer):
        order_id = serializers.IntegerField()
        success_url = serializers.URLField(required=False)
        cancel_url = serializers.URLField(required=False)

    def post(self, request, *args, **kwargs):
        if not settings.STRIPE_SECRET_KEY:
            return Response(
                {"detail": "Stripe is not configured on server."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        serializer = self.InputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        order = (
            Order.objects.filter(user=request.user, pk=serializer.validated_data["order_id"])
            .prefetch_related("items__product")
            .first()
        )
        if not order:
            return Response({"detail": "Order not found."}, status=status.HTTP_404_NOT_FOUND)

        if order.payment_status == Order.PaymentStatus.PAID:
            return Response({"detail": "Order is already paid."}, status=status.HTTP_400_BAD_REQUEST)

        if not order.items.exists():
            return Response({"detail": "Order has no items."}, status=status.HTTP_400_BAD_REQUEST)

        stripe.api_key = settings.STRIPE_SECRET_KEY
        default_success_url = f"{settings.FRONTEND_URL}/orders?payment=success&order_id={order.id}"
        default_cancel_url = f"{settings.FRONTEND_URL}/cart?payment=cancelled&order_id={order.id}"
        success_url = serializer.validated_data.get("success_url", default_success_url)
        cancel_url = serializer.validated_data.get("cancel_url", default_cancel_url)

        line_items = []
        for item in order.items.all():
            amount_cents = int((Decimal(item.price) * Decimal("100")).quantize(Decimal("1")))
            line_items.append(
                {
                    "price_data": {
                        "currency": "usd",
                        "product_data": {"name": item.product.name},
                        "unit_amount": amount_cents,
                    },
                    "quantity": item.quantity,
                }
            )

        checkout_session = stripe.checkout.Session.create(
            mode="payment",
            line_items=line_items,
            success_url=f"{success_url}&session_id={{CHECKOUT_SESSION_ID}}",
            cancel_url=cancel_url,
            metadata={"order_id": str(order.id), "user_id": str(request.user.id)},
            client_reference_id=str(order.id),
        )

        order.payment_provider = Order.PaymentProvider.STRIPE
        order.payment_status = Order.PaymentStatus.PENDING
        order.payment_reference = checkout_session.id
        order.save(update_fields=["payment_provider", "payment_status", "payment_reference", "updated_at"])

        return Response(
            {"checkout_url": checkout_session.url, "session_id": checkout_session.id},
            status=status.HTTP_200_OK,
        )


class CreateStripePaymentIntentView(APIView):
    permission_classes = [AllowAny]

    class InputSerializer(serializers.Serializer):
        order_id = serializers.IntegerField()
        checkout_token = serializers.CharField(required=False, allow_blank=True)

    def post(self, request, *args, **kwargs):
        if not settings.STRIPE_SECRET_KEY:
            return Response(
                {"detail": "Stripe is not configured on server."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        serializer = self.InputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        checkout_token = serializer.validated_data.get("checkout_token", "").strip()
        order_id = serializer.validated_data["order_id"]

        if request.user.is_authenticated:
            order = (
                Order.objects.filter(user=request.user, pk=order_id)
                .prefetch_related("items__product")
                .first()
            )
        else:
            if not checkout_token:
                return Response({"detail": "Checkout token is required."}, status=status.HTTP_400_BAD_REQUEST)
            order = (
                Order.objects.filter(pk=order_id, checkout_token=checkout_token, user__isnull=True)
                .prefetch_related("items__product")
                .first()
            )

        if not order:
            return Response({"detail": "Order not found."}, status=status.HTTP_404_NOT_FOUND)
        if order.payment_status == Order.PaymentStatus.PAID:
            return Response({"detail": "Order is already paid."}, status=status.HTTP_400_BAD_REQUEST)
        if not order.items.exists():
            return Response({"detail": "Order has no items."}, status=status.HTTP_400_BAD_REQUEST)

        amount_cents = int((Decimal(order.total) * Decimal("100")).quantize(Decimal("1")))
        if amount_cents <= 0:
            return Response({"detail": "Order total must be greater than zero."}, status=status.HTTP_400_BAD_REQUEST)

        stripe.api_key = settings.STRIPE_SECRET_KEY
        payment_intent = stripe.PaymentIntent.create(
            amount=amount_cents,
            currency="usd",
            automatic_payment_methods={"enabled": True},
            metadata={
                "order_id": str(order.id),
                "user_id": str(order.user_id or "guest"),
            },
        )

        order.payment_provider = Order.PaymentProvider.STRIPE
        order.payment_status = Order.PaymentStatus.PENDING
        order.payment_reference = payment_intent.id
        order.save(update_fields=["payment_provider", "payment_status", "payment_reference", "updated_at"])

        return Response(
            {
                "client_secret": payment_intent.client_secret,
                "payment_intent_id": payment_intent.id,
                "amount": amount_cents,
                "currency": "usd",
            },
            status=status.HTTP_200_OK,
        )


def _resolve_order_for_payment(request, order_id: int, checkout_token: str):
    if request.user.is_authenticated:
        return (
            Order.objects.filter(user=request.user, pk=order_id)
            .prefetch_related("items__product")
            .first()
        )

    if not checkout_token:
        return None

    return (
        Order.objects.filter(pk=order_id, checkout_token=checkout_token, user__isnull=True)
        .prefetch_related("items__product")
        .first()
    )


def _paypal_access_token():
    if not settings.PAYPAL_CLIENT_ID or not settings.PAYPAL_CLIENT_SECRET:
        return None

    token_response = requests.post(
        f"{settings.PAYPAL_BASE_URL}/v1/oauth2/token",
        data={"grant_type": "client_credentials"},
        auth=(settings.PAYPAL_CLIENT_ID, settings.PAYPAL_CLIENT_SECRET),
        headers={"Accept": "application/json"},
        timeout=15,
    )
    if not token_response.ok:
        return None

    token_data = token_response.json()
    return token_data.get("access_token")


class CreatePayPalOrderView(APIView):
    permission_classes = [AllowAny]

    class InputSerializer(serializers.Serializer):
        order_id = serializers.IntegerField()
        checkout_token = serializers.CharField(required=False, allow_blank=True)

    def post(self, request, *args, **kwargs):
        serializer = self.InputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        order_id = serializer.validated_data["order_id"]
        checkout_token = serializer.validated_data.get("checkout_token", "").strip()
        order = _resolve_order_for_payment(request, order_id, checkout_token)

        if not order:
            if request.user.is_authenticated:
                return Response({"detail": "Order not found."}, status=status.HTTP_404_NOT_FOUND)
            return Response({"detail": "Checkout token is required."}, status=status.HTTP_400_BAD_REQUEST)
        if order.payment_status == Order.PaymentStatus.PAID:
            return Response({"detail": "Order is already paid."}, status=status.HTTP_400_BAD_REQUEST)
        if not order.items.exists():
            return Response({"detail": "Order has no items."}, status=status.HTTP_400_BAD_REQUEST)

        access_token = _paypal_access_token()
        if not access_token:
            return Response(
                {"detail": "PayPal is not configured on server."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        payload = {
            "intent": "CAPTURE",
            "purchase_units": [
                {
                    "reference_id": str(order.id),
                    "amount": {
                        "currency_code": "USD",
                        "value": str(Decimal(order.total).quantize(Decimal("0.01"))),
                    },
                }
            ],
            "application_context": {
                "brand_name": "Celestine Elite",
                "shipping_preference": "NO_SHIPPING",
                "user_action": "PAY_NOW",
            },
        }

        create_response = requests.post(
            f"{settings.PAYPAL_BASE_URL}/v2/checkout/orders",
            json=payload,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {access_token}",
            },
            timeout=20,
        )

        if not create_response.ok:
            return Response(
                {"detail": "Unable to initialize PayPal payment."},
                status=status.HTTP_502_BAD_GATEWAY,
            )

        create_data = create_response.json()
        paypal_order_id = create_data.get("id", "")
        if not paypal_order_id:
            return Response(
                {"detail": "PayPal order id missing."},
                status=status.HTTP_502_BAD_GATEWAY,
            )

        order.payment_provider = Order.PaymentProvider.PAYPAL
        order.payment_status = Order.PaymentStatus.PENDING
        order.payment_reference = paypal_order_id
        order.save(update_fields=["payment_provider", "payment_status", "payment_reference", "updated_at"])

        return Response(
            {
                "paypal_order_id": paypal_order_id,
                "status": create_data.get("status", "CREATED"),
            },
            status=status.HTTP_200_OK,
        )


class CapturePayPalOrderView(APIView):
    permission_classes = [AllowAny]

    class InputSerializer(serializers.Serializer):
        order_id = serializers.IntegerField()
        paypal_order_id = serializers.CharField()
        checkout_token = serializers.CharField(required=False, allow_blank=True)

    def post(self, request, *args, **kwargs):
        serializer = self.InputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        order_id = serializer.validated_data["order_id"]
        paypal_order_id = serializer.validated_data["paypal_order_id"].strip()
        checkout_token = serializer.validated_data.get("checkout_token", "").strip()

        order = _resolve_order_for_payment(request, order_id, checkout_token)
        if not order:
            if request.user.is_authenticated:
                return Response({"detail": "Order not found."}, status=status.HTTP_404_NOT_FOUND)
            return Response({"detail": "Checkout token is required."}, status=status.HTTP_400_BAD_REQUEST)

        access_token = _paypal_access_token()
        if not access_token:
            return Response(
                {"detail": "PayPal is not configured on server."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        capture_response = requests.post(
            f"{settings.PAYPAL_BASE_URL}/v2/checkout/orders/{paypal_order_id}/capture",
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {access_token}",
            },
            timeout=20,
        )

        if not capture_response.ok:
            order.payment_status = Order.PaymentStatus.FAILED
            order.status = Order.Status.CANCELLED
            order.save(update_fields=["payment_status", "status", "updated_at"])
            return Response(
                {"detail": "PayPal capture failed."},
                status=status.HTTP_502_BAD_GATEWAY,
            )

        capture_data = capture_response.json()
        capture_status = capture_data.get("status", "")
        if capture_status != "COMPLETED":
            order.payment_status = Order.PaymentStatus.FAILED
            order.status = Order.Status.CANCELLED
            order.save(update_fields=["payment_status", "status", "updated_at"])
            return Response(
                {"detail": "PayPal payment not completed."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        order.payment_provider = Order.PaymentProvider.PAYPAL
        was_paid = order.payment_status == Order.PaymentStatus.PAID
        order.payment_status = Order.PaymentStatus.PAID
        order.status = Order.Status.PAID
        order.paid_at = timezone.now()
        order.payment_reference = paypal_order_id
        order.save(
            update_fields=[
                "payment_provider",
                "payment_status",
                "status",
                "paid_at",
                "payment_reference",
                "updated_at",
            ]
        )
        if not was_paid:
            send_payment_confirmation_email(order)

        return Response(
            {"detail": "Payment captured.", "order_id": order.id, "status": order.payment_status},
            status=status.HTTP_200_OK,
        )


class TrackOrderView(APIView):
    permission_classes = [AllowAny]

    class InputSerializer(serializers.Serializer):
        order_id = serializers.IntegerField()
        guest_email = serializers.EmailField(required=False, allow_blank=True)

    def post(self, request, *args, **kwargs):
        serializer = self.InputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        order_id = serializer.validated_data["order_id"]
        guest_email = serializer.validated_data.get("guest_email", "").strip().lower()

        if request.user.is_authenticated:
            order = (
                Order.objects.filter(user=request.user, pk=order_id)
                .prefetch_related("items__product")
                .first()
            )
        else:
            if not guest_email:
                return Response(
                    {"detail": "Email is required for guest order tracking."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            order = (
                Order.objects.filter(
                    pk=order_id,
                    user__isnull=True,
                    guest_email__iexact=guest_email,
                )
                .prefetch_related("items__product")
                .first()
            )

        if not order:
            return Response({"detail": "Order not found."}, status=status.HTTP_404_NOT_FOUND)

        items = [
            {
                "name": item.product.name,
                "slug": item.product.slug,
                "quantity": item.quantity,
                "price": str(item.price),
            }
            for item in order.items.all()
        ]

        return Response(
            {
                "id": order.id,
                "status": order.status,
                "payment_status": order.payment_status,
                "payment_provider": order.payment_provider,
                "shipping_method": order.shipping_method,
                "subtotal": str(order.subtotal),
                "discount_amount": str(order.discount_amount),
                "coupon_code": order.coupon_code_snapshot,
                "tax_amount": str(order.tax_amount),
                "shipping_amount": str(order.shipping_amount),
                "total": str(order.total),
                "created_at": order.created_at,
                "paid_at": order.paid_at,
                "customer_name": order.customer_name,
                "customer_phone": order.customer_phone,
                "guest_email": order.guest_email,
                "address_line_1": order.address_line_1,
                "address_line_2": order.address_line_2,
                "city": order.city,
                "state": order.state,
                "postal_code": order.postal_code,
                "country": order.country,
                "items": items,
            },
            status=status.HTTP_200_OK,
        )


class StripeWebhookView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request, *args, **kwargs):
        if not settings.STRIPE_SECRET_KEY or not settings.STRIPE_WEBHOOK_SECRET:
            return Response(
                {"detail": "Stripe webhook is not configured."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        stripe.api_key = settings.STRIPE_SECRET_KEY
        signature = request.META.get("HTTP_STRIPE_SIGNATURE", "")

        try:
            event = stripe.Webhook.construct_event(
                payload=request.body,
                sig_header=signature,
                secret=settings.STRIPE_WEBHOOK_SECRET,
            )
        except ValueError:
            return Response({"detail": "Invalid payload."}, status=status.HTTP_400_BAD_REQUEST)
        except stripe.error.SignatureVerificationError:
            return Response({"detail": "Invalid signature."}, status=status.HTTP_400_BAD_REQUEST)

        event_type = event.get("type")
        data_object = event.get("data", {}).get("object", {})

        metadata = data_object.get("metadata", {})
        order_id = metadata.get("order_id") or data_object.get("client_reference_id")

        if not order_id:
            return Response({"received": True}, status=status.HTTP_200_OK)

        order = Order.objects.filter(pk=order_id).first()
        if not order:
            return Response({"received": True}, status=status.HTTP_200_OK)

        if event_type in ("checkout.session.completed", "payment_intent.succeeded"):
            payment_ref = data_object.get("payment_intent") or data_object.get("id") or ""
            was_paid = order.payment_status == Order.PaymentStatus.PAID
            order.payment_status = Order.PaymentStatus.PAID
            order.status = Order.Status.PAID
            order.paid_at = timezone.now()
            if payment_ref:
                order.payment_reference = str(payment_ref)
            order.save(
                update_fields=["payment_status", "status", "paid_at", "payment_reference", "updated_at"]
            )
            if not was_paid:
                send_payment_confirmation_email(order)
        elif event_type == "payment_intent.payment_failed":
            payment_ref = data_object.get("id") or ""
            order.payment_status = Order.PaymentStatus.FAILED
            order.status = Order.Status.CANCELLED
            order.paid_at = None
            if payment_ref:
                order.payment_reference = str(payment_ref)
            order.save(
                update_fields=["payment_status", "status", "paid_at", "payment_reference", "updated_at"]
            )

        return Response({"received": True}, status=status.HTTP_200_OK)


class RegisterView(generics.CreateAPIView):
    queryset = User.objects.all()
    serializer_class = RegisterSerializer


class ProfileView(generics.RetrieveUpdateAPIView):
    serializer_class = ProfileSerializer
    permission_classes = [IsAuthenticated]

    def get_object(self):
        return self.request.user


class ChangePasswordView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, *args, **kwargs):
        serializer = ChangePasswordSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)

        user = request.user
        user.set_password(serializer.validated_data["new_password"])
        user.save(update_fields=["password"])

        return Response({"detail": "Password updated successfully."}, status=status.HTTP_200_OK)


class GoogleAuthView(APIView):
    permission_classes = [AllowAny]

    class InputSerializer(serializers.Serializer):
        credential = serializers.CharField()

    def post(self, request, *args, **kwargs):
        if not settings.GOOGLE_CLIENT_ID:
            return Response({"detail": "Google login is not configured."}, status=status.HTTP_503_SERVICE_UNAVAILABLE)
        try:
            from google.auth.transport import requests as google_requests
            from google.oauth2 import id_token as google_id_token
        except Exception:
            return Response(
                {"detail": "Google auth dependencies are missing on server."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        serializer = self.InputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        credential = serializer.validated_data["credential"].strip()
        try:
            claims = google_id_token.verify_oauth2_token(
                credential,
                google_requests.Request(),
                settings.GOOGLE_CLIENT_ID,
            )
            if claims.get("iss") not in ("https://accounts.google.com", "accounts.google.com"):
                raise ValueError("Invalid issuer")
        except Exception:
            return Response({"detail": "Invalid Google credential."}, status=status.HTTP_400_BAD_REQUEST)

        email = str(claims.get("email", "")).strip().lower()
        email_verified = claims.get("email_verified", False)
        if email and not bool(email_verified):
            return Response({"detail": "Google email is not verified."}, status=status.HTTP_400_BAD_REQUEST)

        user = _get_or_create_social_user(
            provider="google",
            sub=str(claims.get("sub", "")),
            email=email,
            first_name=str(claims.get("given_name", "")).strip(),
            last_name=str(claims.get("family_name", "")).strip(),
            full_name=str(claims.get("name", "")).strip(),
        )
        tokens = _issue_jwt_for_user(user)
        tokens["username"] = user.username
        return Response(tokens, status=status.HTTP_200_OK)


class AppleAuthView(APIView):
    permission_classes = [AllowAny]

    class InputSerializer(serializers.Serializer):
        id_token = serializers.CharField()
        first_name = serializers.CharField(required=False, allow_blank=True)
        last_name = serializers.CharField(required=False, allow_blank=True)

    def post(self, request, *args, **kwargs):
        if not settings.APPLE_CLIENT_ID:
            return Response({"detail": "Apple login is not configured."}, status=status.HTTP_503_SERVICE_UNAVAILABLE)

        serializer = self.InputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        id_token = serializer.validated_data["id_token"].strip()

        try:
            jwks_client = PyJWKClient("https://appleid.apple.com/auth/keys")
            signing_key = jwks_client.get_signing_key_from_jwt(id_token)
            claims = jwt.decode(
                id_token,
                signing_key.key,
                algorithms=["RS256"],
                audience=settings.APPLE_CLIENT_ID,
                issuer="https://appleid.apple.com",
            )
        except Exception:
            return Response({"detail": "Invalid Apple credential."}, status=status.HTTP_400_BAD_REQUEST)

        email = str(claims.get("email", "")).strip().lower()
        email_verified_raw = claims.get("email_verified", False)
        email_verified = str(email_verified_raw).lower() in ("true", "1")
        if email and not email_verified:
            return Response({"detail": "Apple email is not verified."}, status=status.HTTP_400_BAD_REQUEST)

        first_name = serializer.validated_data.get("first_name", "").strip()
        last_name = serializer.validated_data.get("last_name", "").strip()
        full_name = " ".join(part for part in [first_name, last_name] if part).strip()

        user = _get_or_create_social_user(
            provider="apple",
            sub=str(claims.get("sub", "")),
            email=email,
            first_name=first_name,
            last_name=last_name,
            full_name=full_name,
        )
        tokens = _issue_jwt_for_user(user)
        tokens["username"] = user.username
        return Response(tokens, status=status.HTTP_200_OK)


class ContactMessageView(APIView):
    permission_classes = [AllowAny]

    class InputSerializer(serializers.Serializer):
        name = serializers.CharField(max_length=120)
        email = serializers.EmailField()
        subject = serializers.CharField(max_length=160)
        message = serializers.CharField(max_length=4000)

    def post(self, request, *args, **kwargs):
        serializer = self.InputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        payload = serializer.validated_data
        send_contact_message_email(
            name=payload["name"].strip(),
            email=payload["email"].strip(),
            subject=payload["subject"].strip(),
            message=payload["message"].strip(),
        )
        return Response({"detail": "Message sent successfully."}, status=status.HTTP_200_OK)
