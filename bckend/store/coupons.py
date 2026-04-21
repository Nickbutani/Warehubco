from decimal import Decimal

from django.utils import timezone

from .models import Coupon


def _money(value: Decimal) -> Decimal:
    return Decimal(value).quantize(Decimal("0.01"))


def resolve_coupon_discount(coupon_code: str, subtotal: Decimal):
    code = (coupon_code or "").strip().upper()
    if not code:
        return None, Decimal("0.00"), None

    coupon = Coupon.objects.filter(code=code, is_active=True).first()
    if not coupon:
        return None, Decimal("0.00"), "Coupon not found or inactive."

    now = timezone.now()
    if coupon.starts_at and now < coupon.starts_at:
        return None, Decimal("0.00"), "Coupon is not active yet."
    if coupon.ends_at and now > coupon.ends_at:
        return None, Decimal("0.00"), "Coupon has expired."
    if coupon.usage_limit is not None and coupon.used_count >= coupon.usage_limit:
        return None, Decimal("0.00"), "Coupon usage limit reached."
    if subtotal < coupon.min_subtotal:
        return None, Decimal("0.00"), f"Coupon requires minimum subtotal of ${coupon.min_subtotal}."

    if coupon.discount_type == Coupon.DiscountType.PERCENT:
        discount = subtotal * (coupon.amount / Decimal("100"))
    else:
        discount = coupon.amount

    if coupon.max_discount is not None:
        discount = min(discount, coupon.max_discount)

    discount = min(discount, subtotal)
    return coupon, _money(discount), None

