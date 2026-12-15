from celery import shared_task


@shared_task
def run_ocr_helper(kyc_id: str):
    """
    Non-blocking helper that pre-fills metadata for the admin reviewer.
    Sprint-1 placeholder: real pytesseract OCR will be added later.
    IMPORTANT (spec): low OCR confidence must NEVER auto-reject a customer.
    """
    from .models import UserKYC

    kyc = UserKYC.objects.filter(id=kyc_id).first()
    if not kyc:
        return
    kyc.ocr_extracted_data = {"ocr": "not_run_yet", "note": "OCR helper placeholder"}
    kyc.save(update_fields=["ocr_extracted_data", "updated_at"])
