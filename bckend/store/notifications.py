from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.utils.html import escape


def _customer_email(order):
    if order.user and order.user.email:
        return order.user.email
    return order.guest_email or ""


def _from_email():
    return getattr(settings, "DEFAULT_FROM_EMAIL", "no-reply@celestineelite.com")


def _logo_url():
    frontend = getattr(settings, "FRONTEND_URL", "http://localhost:3000").rstrip("/")
    return f"{frontend}/brand/celestine-monogram.svg"


def _brand_wrapper(title: str, subtitle: str, content_html: str) -> str:
    return f"""
    <div style="background:#f4f1ea;padding:28px 12px;font-family:Arial,sans-serif;color:#0b1220;">
      <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="max-width:640px;margin:0 auto;background:#ffffff;border:1px solid #e5e7eb;border-radius:16px;overflow:hidden;">
        <tr>
          <td style="background:#0b1220;padding:20px 24px;">
            <img src="{_logo_url()}" alt="Celestine Elite" width="36" height="36" style="display:block;border:1px solid #c8a96b;border-radius:999px;" />
            <div style="font-size:12px;letter-spacing:2px;text-transform:uppercase;color:#c8a96b;">Celestine Elite</div>
            <div style="margin-top:8px;font-size:24px;line-height:1.3;color:#f4f1ea;">{escape(title)}</div>
            <div style="margin-top:6px;font-size:14px;color:#cfd7e4;">{escape(subtitle)}</div>
          </td>
        </tr>
        <tr>
          <td style="padding:24px;">
            {content_html}
          </td>
        </tr>
        <tr>
          <td style="padding:16px 24px;border-top:1px solid #e5e7eb;font-size:12px;color:#6b7280;">
            Celestine Elite • Luxury Jewelry House
          </td>
        </tr>
      </table>
    </div>
    """


def _send_html_email(*, subject: str, to: list[str], text_body: str, html_body: str, reply_to: list[str] | None = None):
    message = EmailMultiAlternatives(
        subject=subject,
        body=text_body,
        from_email=_from_email(),
        to=to,
        reply_to=reply_to or [],
    )
    message.attach_alternative(html_body, "text/html")
    message.send(fail_silently=False)


def send_payment_confirmation_email(order):
    recipient = _customer_email(order)
    if not recipient:
        return

    customer_name = order.customer_name or "Customer"
    subject = f"Payment Confirmed • Order #{order.id}"
    text_body = (
        f"Hi {customer_name},\n\n"
        f"Your payment for order #{order.id} was confirmed.\n"
        f"Total charged: ${order.total}\n\n"
        "Thank you for shopping with Celestine Elite."
    )
    html_body = _brand_wrapper(
        title="Payment Confirmed",
        subtitle=f"Order #{order.id}",
        content_html=(
            f"<p style='margin:0 0 14px;font-size:15px;'>Hi {escape(customer_name)},</p>"
            "<p style='margin:0 0 18px;font-size:15px;color:#344256;'>Your payment has been successfully confirmed.</p>"
            f"<p style='margin:0 0 8px;font-size:14px;'><strong>Order:</strong> #{order.id}</p>"
            f"<p style='margin:0 0 18px;font-size:14px;'><strong>Total Charged:</strong> ${escape(str(order.total))}</p>"
            "<p style='margin:0;font-size:14px;color:#344256;'>Thank you for shopping with Celestine Elite.</p>"
        ),
    )
    _send_html_email(subject=subject, to=[recipient], text_body=text_body, html_body=html_body)


def send_order_status_email(order):
    recipient = _customer_email(order)
    if not recipient:
        return

    customer_name = order.customer_name or "Customer"
    status_label = order.get_status_display()
    payment_status_label = order.get_payment_status_display()
    subject = f"Order Update • #{order.id} is now {status_label}"
    text_body = (
        f"Hi {customer_name},\n\n"
        f"Your order #{order.id} status is now: {status_label}.\n"
        f"Payment status: {payment_status_label}.\n\n"
        "Thanks for choosing Celestine Elite."
    )
    html_body = _brand_wrapper(
        title="Order Status Updated",
        subtitle=f"Order #{order.id}",
        content_html=(
            f"<p style='margin:0 0 14px;font-size:15px;'>Hi {escape(customer_name)},</p>"
            "<p style='margin:0 0 18px;font-size:15px;color:#344256;'>Here is your latest order update:</p>"
            f"<p style='margin:0 0 8px;font-size:14px;'><strong>Order Status:</strong> {escape(status_label)}</p>"
            f"<p style='margin:0 0 18px;font-size:14px;'><strong>Payment Status:</strong> {escape(payment_status_label)}</p>"
            "<p style='margin:0;font-size:14px;color:#344256;'>Thanks for choosing Celestine Elite.</p>"
        ),
    )
    _send_html_email(subject=subject, to=[recipient], text_body=text_body, html_body=html_body)


def send_contact_message_email(*, name: str, email: str, subject: str, message: str):
    recipient = getattr(settings, "EMAIL_HOST_USER", "") or getattr(
        settings, "DEFAULT_FROM_EMAIL", "no-reply@celestineelite.com"
    )
    if not recipient:
        return

    email_subject = f"Contact Inquiry • {subject}"
    text_body = (
        "New inquiry from storefront contact form.\n\n"
        f"Name: {name}\n"
        f"Email: {email}\n"
        f"Subject: {subject}\n\n"
        "Message:\n"
        f"{message}"
    )
    html_body = _brand_wrapper(
        title="New Contact Inquiry",
        subtitle=subject,
        content_html=(
            f"<p style='margin:0 0 10px;font-size:14px;'><strong>Name:</strong> {escape(name)}</p>"
            f"<p style='margin:0 0 10px;font-size:14px;'><strong>Email:</strong> {escape(email)}</p>"
            f"<p style='margin:0 0 16px;font-size:14px;'><strong>Subject:</strong> {escape(subject)}</p>"
            "<p style='margin:0 0 8px;font-size:14px;'><strong>Message:</strong></p>"
            f"<div style='font-size:14px;line-height:1.6;color:#344256;border:1px solid #e5e7eb;background:#f9fafb;border-radius:10px;padding:12px;white-space:pre-wrap;'>{escape(message)}</div>"
        ),
    )
    _send_html_email(
        subject=email_subject,
        to=[recipient],
        text_body=text_body,
        html_body=html_body,
        reply_to=[email],
    )
