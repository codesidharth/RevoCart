from decimal import Decimal
from django.core.exceptions import ValidationError
from ..models import Payment, Order


def initiate_payment(order, method):
    """
    Safe local sandbox adapter. Replace the provider call in this function
    with a verified payment gateway integration before accepting real payments.
    """
    if method == Order.PaymentMethod.COD:
        payment = Payment.objects.create(order=order, method=method, amount=order.total_amount,
                                         status=Payment.Status.PENDING)
        return payment
    if method == Order.PaymentMethod.PAY_AT_STORE:
        return Payment.objects.create(order=order, method=method, amount=order.total_amount,
                                      status=Payment.Status.PENDING)
    if method in (Order.PaymentMethod.SANDBOX, Order.PaymentMethod.UPI, Order.PaymentMethod.WALLET):
        # UPI and wallet remain pending until a real provider callback verifies payment.
        state = Payment.Status.SUCCESS if method == Order.PaymentMethod.SANDBOX else Payment.Status.PENDING
        return Payment.objects.create(order=order, method=method, amount=order.total_amount, status=state,
                                       provider_reference=f"LOCAL-{order.order_number}")
    raise ValidationError("Unsupported payment method.")


def verify_sandbox_payment(payment, success=True):
    if payment.method != Order.PaymentMethod.SANDBOX:
        raise ValidationError("Only sandbox payments can be manually verified here.")
    payment.status = Payment.Status.SUCCESS if success else Payment.Status.FAILED
    payment.save(update_fields=["status", "updated_at"])
    return payment
