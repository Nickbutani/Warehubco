from django.urls import path
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from .views import (
    AppleAuthView,
    CartItemDetail,
    CartItemList,
    ChangePasswordView,
    ContactMessageView,
    CreatePayPalOrderView,
    ConfirmOrderPaymentView,
    ClearCartView,
    CreateStripeCheckoutSessionView,
    CreateStripePaymentIntentView,
    GoogleAuthView,
    CapturePayPalOrderView,
    OrderDetailView,
    OrderListCreateView,
    OrderPricingQuoteView,
    ProfileView,
    ProductBySlugDetail,
    ProductDetail,
    ProductList,
    RegisterView,
    StripeWebhookView,
    TrackOrderView,
)

urlpatterns = [
    path("register/", RegisterView.as_view(), name="register"),
    path("login/", TokenObtainPairView.as_view(), name="login"),
    path("refresh/", TokenRefreshView.as_view(), name="refresh"),
    path("auth/google/", GoogleAuthView.as_view(), name="auth-google"),
    path("auth/apple/", AppleAuthView.as_view(), name="auth-apple"),
    path("profile/", ProfileView.as_view(), name="profile"),
    path("profile/change-password/", ChangePasswordView.as_view(), name="change-password"),
    path("contact/", ContactMessageView.as_view(), name="contact-message"),

    path("products/", ProductList.as_view(), name="product-list"),
    path("products/slug/<slug:slug>/", ProductBySlugDetail.as_view(), name="product-detail-by-slug"),
    path("products/<int:pk>/", ProductDetail.as_view(), name="product-detail"),

    path("cart/", CartItemList.as_view(), name="cart-items"),
    path("cart/<int:pk>/", CartItemDetail.as_view(), name="cart-item-detail"),
    path("cart/clear/", ClearCartView.as_view(), name="cart-clear"),

    path("orders/", OrderListCreateView.as_view(), name="order-list-create"),
    path("orders/pricing-quote/", OrderPricingQuoteView.as_view(), name="order-pricing-quote"),
    path("orders/track/", TrackOrderView.as_view(), name="order-track"),
    path("orders/<int:pk>/confirm-payment/", ConfirmOrderPaymentView.as_view(), name="order-confirm-payment"),
    path("orders/<int:pk>/", OrderDetailView.as_view(), name="order-detail"),
    path("payments/stripe/checkout-session/", CreateStripeCheckoutSessionView.as_view(), name="stripe-checkout-session"),
    path("payments/stripe/payment-intent/", CreateStripePaymentIntentView.as_view(), name="stripe-payment-intent"),
    path("payments/stripe/webhook/", StripeWebhookView.as_view(), name="stripe-webhook"),
    path("payments/paypal/create-order/", CreatePayPalOrderView.as_view(), name="paypal-create-order"),
    path("payments/paypal/capture-order/", CapturePayPalOrderView.as_view(), name="paypal-capture-order"),
]
