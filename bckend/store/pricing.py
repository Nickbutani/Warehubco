from decimal import Decimal, ROUND_HALF_UP

from django.db.models import Q

from .models import ShippingRule, TaxRule

TAX_RATES_US = {
    "CA": Decimal("0.0875"),
    "NY": Decimal("0.08875"),
    "TX": Decimal("0.0825"),
    "FL": Decimal("0.0700"),
    "IL": Decimal("0.1025"),
}

DEFAULT_US_TAX_RATE = Decimal("0.0725")

SHIPPING_METHOD_SURCHARGE = {
    "standard": Decimal("0.00"),
    "express": Decimal("12.00"),
    "priority": Decimal("25.00"),
}

SHIPPING_METHOD_LABELS = {
    "standard": "Standard (5-7 business days)",
    "express": "Express (2-3 business days)",
    "priority": "Priority (next business day)",
}


def _to_money(value: Decimal) -> Decimal:
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def normalize_country(country: str) -> str:
    value = (country or "").strip().lower()
    aliases = {
        "usa": "us",
        "u.s.a.": "us",
        "united states": "us",
        "united states of america": "us",
        "canada": "ca",
        "uk": "gb",
        "u.k.": "gb",
        "united kingdom": "gb",
        "great britain": "gb",
    }
    return aliases.get(value, value)


def normalize_state(state: str) -> str:
    return (state or "").strip().upper()


def get_tax_rate(country: str, state: str) -> Decimal:
    country_code = normalize_country(country)
    state_code = normalize_state(state)

    state_rule = (
        TaxRule.objects.filter(
            is_active=True,
            country_code=country_code.upper(),
            state_code=state_code,
        )
        .order_by("priority")
        .first()
    )
    if state_rule:
        return state_rule.rate

    country_rule = (
        TaxRule.objects.filter(
            is_active=True,
            country_code=country_code.upper(),
            state_code="",
        )
        .order_by("priority")
        .first()
    )
    if country_rule:
        return country_rule.rate

    world_rule = (
        TaxRule.objects.filter(
            is_active=True,
            country_code="WW",
            state_code="",
        )
        .order_by("priority")
        .first()
    )
    if world_rule:
        return world_rule.rate

    # Fallback defaults if no admin rule exists yet.
    if country_code == "us":
        return TAX_RATES_US.get(state_code, DEFAULT_US_TAX_RATE)
    if country_code == "ca":
        return Decimal("0.0500")
    if country_code == "gb":
        return Decimal("0.2000")
    return Decimal("0.0000")


def get_shipping_amount(subtotal: Decimal, country: str) -> Decimal:
    country_code = normalize_country(country)

    if subtotal <= Decimal("0.00"):
        return Decimal("0.00")

    country_rule = (
        ShippingRule.objects.filter(
            is_active=True,
            country_code=country_code.upper(),
            min_subtotal__lte=subtotal,
        )
        .filter(Q(max_subtotal__isnull=True) | Q(max_subtotal__gte=subtotal))
        .order_by("priority", "-min_subtotal")
        .first()
    )
    if country_rule:
        return country_rule.amount

    world_rule = (
        ShippingRule.objects.filter(
            is_active=True,
            country_code="WW",
            min_subtotal__lte=subtotal,
        )
        .filter(Q(max_subtotal__isnull=True) | Q(max_subtotal__gte=subtotal))
        .order_by("priority", "-min_subtotal")
        .first()
    )
    if world_rule:
        return world_rule.amount

    # Fallback defaults if no admin rule exists yet.
    if country_code == "us":
        if subtotal >= Decimal("500.00"):
            return Decimal("0.00")
        if subtotal >= Decimal("150.00"):
            return Decimal("9.00")
        return Decimal("15.00")

    if country_code in {"ca", "gb"}:
        return Decimal("20.00")

    return Decimal("35.00")


def get_shipping_options(subtotal: Decimal, country: str):
    base_amount = _to_money(get_shipping_amount(subtotal, country))
    options = []
    for key in ("standard", "express", "priority"):
        surcharge = SHIPPING_METHOD_SURCHARGE[key]
        total_shipping = _to_money(base_amount + surcharge)
        options.append(
            {
                "key": key,
                "label": SHIPPING_METHOD_LABELS[key],
                "amount": total_shipping,
                "surcharge": surcharge,
            }
        )
    return options


def calculate_order_totals(
    subtotal: Decimal,
    country: str,
    state: str,
    shipping_method: str = "standard",
    discount_amount: Decimal = Decimal("0.00"),
):
    discount_amount = _to_money(max(Decimal(discount_amount), Decimal("0.00")))
    discounted_subtotal = _to_money(max(subtotal - discount_amount, Decimal("0.00")))
    tax_rate = get_tax_rate(country, state)
    tax_amount = _to_money(discounted_subtotal * tax_rate)
    shipping_method_normalized = (shipping_method or "standard").strip().lower()
    if shipping_method_normalized not in SHIPPING_METHOD_SURCHARGE:
        shipping_method_normalized = "standard"

    base_shipping = _to_money(get_shipping_amount(subtotal, country))
    shipping_amount = _to_money(base_shipping + SHIPPING_METHOD_SURCHARGE[shipping_method_normalized])
    total = _to_money(discounted_subtotal + tax_amount + shipping_amount)

    return {
        "tax_rate": tax_rate,
        "discount_amount": discount_amount,
        "discounted_subtotal": discounted_subtotal,
        "tax_amount": tax_amount,
        "shipping_method": shipping_method_normalized,
        "base_shipping": base_shipping,
        "shipping_amount": shipping_amount,
        "total": total,
    }
