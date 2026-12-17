from rest_framework.exceptions import APIException


class M2Error(APIException):
    """
    Base error for every Module 2 business rule (coupons, flash sales, referrals, wallet, escrow).

    It is a DRF APIException on purpose: when a service function raises it inside ANY DRF view
    (ours, or Bhavesh's checkout), DRF automatically answers with HTTP 400 (or the given status) and

        {"detail": "<human message>", "code": "<machine_code>"}

    - the same body shape as Sidharth's IsKYCApproved error, which the frontend already reads.
    """

    status_code = 400
    default_detail = "Request could not be completed."
    default_code = "m2_error"

    def __init__(self, code: str, message: str, status_code: int | None = None):
        self.code = code
        self.message = message
        if status_code is not None:
            self.status_code = status_code
        super().__init__(detail={"detail": message, "code": code})

    def __str__(self):
        return f"{self.code}: {self.message}"


class CouponError(M2Error):
    pass


class FlashSaleError(M2Error):
    pass


class ReferralError(M2Error):
    pass
