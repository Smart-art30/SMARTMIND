import base64, logging
from datetime import datetime
from decimal import Decimal, InvalidOperation
import requests
from django.conf import settings

logger = logging.getLogger(__name__)


def get_mpesa_access_token():
    url = f"{settings.MPESA_BASE_URL}/oauth/v1/generate?grant_type=client_credentials"
    try:
        response = requests.get(url, auth=(settings.MPESA_CONSUMER_KEY, settings.MPESA_CONSUMER_SECRET), timeout=20)
        response.raise_for_status()
        data = response.json()
        token = data.get("access_token")
        if not token:
            logger.error("M-Pesa auth response missing access_token: %s", data)
            return None
        return token
    except requests.RequestException:
        logger.exception("Failed to obtain M-Pesa access token.")
        return None


def normalize_mpesa_phone(phone):
    digits = "".join(ch for ch in str(phone or "") if ch.isdigit())
    if not digits:
        return ""
    if digits.startswith("00254"):
        digits = digits[2:]
    if digits.startswith("254") and len(digits) == 12:
        return digits
    if digits.startswith("0") and len(digits) == 10:
        return "254" + digits[1:]
    if len(digits) == 9 and (digits.startswith("7") or digits.startswith("1")):
        return "254" + digits
    return digits


def generate_mpesa_password():
    shortcode = str(settings.MPESA_SHORTCODE)
    timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
    raw_password = shortcode + settings.MPESA_PASSKEY + timestamp
    password = base64.b64encode(raw_password.encode("utf-8")).decode("utf-8")
    return password, timestamp


def initiate_stk_push(*, phone, amount, account_reference, transaction_description, callback_url):
    normalized_phone = normalize_mpesa_phone(phone)
    if not normalized_phone or len(normalized_phone) != 12:
        return {"success": False, "error": "Invalid Kenyan phone number."}
    try:
        amount = Decimal(str(amount))
    except (InvalidOperation, TypeError, ValueError):
        return {"success": False, "error": "Invalid payment amount."}
    if amount <= 0 or amount != amount.to_integral_value():
        return {"success": False, "error": "Payment amount must be a positive whole number."}
    if not callback_url or not str(callback_url).startswith("https://"):
        return {"success": False, "error": "A publicly accessible HTTPS callback URL is required."}
    business_shortcode = str(settings.MPESA_SHORTCODE).strip()
    if not business_shortcode:
        return {"success": False, "error": "M-Pesa is not configured: MPESA_SHORTCODE is missing."}
    transaction_type = str(getattr(settings, "MPESA_TRANSACTION_TYPE", "CustomerBuyGoodsOnline")).strip()
    if transaction_type not in ("CustomerBuyGoodsOnline", "CustomerPayBillOnline"):
        return {"success": False, "error": "M-Pesa is misconfigured: MPESA_TRANSACTION_TYPE must be 'CustomerBuyGoodsOnline' or 'CustomerPayBillOnline'."}
    if transaction_type == "CustomerBuyGoodsOnline":
        till_number = str(getattr(settings, "MPESA_TILL_NUMBER", "") or "").strip()
        if not till_number:
            return {"success": False, "error": "M-Pesa is misconfigured: MPESA_TILL_NUMBER is required for CustomerBuyGoodsOnline (Till) payments."}
        party_b = till_number
    else:
        party_b = business_shortcode
    access_token = get_mpesa_access_token()
    if not access_token:
        return {"success": False, "error": "Could not authenticate with M-Pesa."}
    password, timestamp = generate_mpesa_password()
    url = f"{settings.MPESA_BASE_URL}/mpesa/stkpush/v1/processrequest"
    payload = {"BusinessShortCode": business_shortcode, "Password": password, "Timestamp": timestamp, "TransactionType": transaction_type, "Amount": int(amount), "PartyA": normalized_phone, "PartyB": party_b, "PhoneNumber": normalized_phone, "CallBackURL": callback_url, "AccountReference": str(account_reference)[:12], "TransactionDesc": str(transaction_description)[:20]}
    logger.info("STK Push payload: BusinessShortCode=%s PartyB=%s TransactionType=%s Amount=%s Phone=%s", business_shortcode, party_b, transaction_type, int(amount), normalized_phone)
    headers = {"Authorization": f"Bearer {access_token}", "Content-Type": "application/json"}
    try:
        response = requests.post(url, json=payload, headers=headers, timeout=30)
        response.raise_for_status()
        data = response.json()
        logger.info("STK Push raw Daraja response: %s", data)
        if data.get("ResponseCode") == "0":
            logger.info("STK Push initiated. CheckoutRequestID=%s", data.get("CheckoutRequestID"))
            return {"success": True, "data": data}
        logger.warning("STK Push rejected: %s", data)
        return {"success": False, "error": data.get("errorMessage", data.get("ResponseDescription", "STK Push failed.")), "data": data}
    except requests.RequestException as exc:
        logger.exception("M-Pesa STK Push request failed.")
        response = getattr(exc, "response", None)
        if response is not None:
            logger.error("Daraja STK Push HTTP error body: %s", response.text)
        return {"success": False, "error": "Could not contact M-Pesa."}


def initiate_paystack_payment(*, email, amount, reference, callback_url=None, metadata=None):
    secret_key = getattr(settings, "PAYSTACK_SECRET_KEY", "")
    if not secret_key:
        logger.error("Paystack secret key is not configured.")
        return {"success": False, "error": "Paystack is not configured."}
    email = str(email or "").strip()
    if not email:
        return {"success": False, "error": "A valid customer email is required."}
    try:
        amount = Decimal(str(amount))
    except (InvalidOperation, TypeError, ValueError):
        return {"success": False, "error": "Invalid payment amount."}
    if not amount.is_finite() or amount <= 0:
        return {"success": False, "error": "Payment amount must be positive."}
    amount_in_cents = amount * 100
    if amount_in_cents != amount_in_cents.to_integral_value():
        return {"success": False, "error": "Amount cannot exceed two decimal places."}
    amount_in_cents = int(amount_in_cents)
    if amount_in_cents < 300:
        return {"success": False, "error": "Paystack payments must be at least KSh 3."}
    reference = str(reference or "").strip()
    if not reference:
        return {"success": False, "error": "Transaction reference is required."}
    url = f"{settings.PAYSTACK_BASE_URL}/transaction/initialize"
    payload = {"email": email, "amount": amount_in_cents, "currency": "KES", "reference": reference, "metadata": metadata or {}}
    resolved_callback = callback_url or getattr(settings, "PAYSTACK_CALLBACK_URL", "")
    if resolved_callback:
        payload["callback_url"] = resolved_callback
    headers = {"Authorization": f"Bearer {secret_key}", "Content-Type": "application/json"}
    try:
        response = requests.post(url, json=payload, headers=headers, timeout=30)
        response.raise_for_status()
        data = response.json()
        if not data.get("status"):
            logger.warning("Paystack initialization rejected. Reference=%s", reference)
            return {"success": False, "error": data.get("message", "Paystack could not initialize payment."), "data": data}
        transaction_data = data.get("data", {})
        authorization_url = transaction_data.get("authorization_url")
        returned_reference = transaction_data.get("reference")
        if not authorization_url or not returned_reference:
            logger.error("Paystack initialization response incomplete. Reference=%s", reference)
            return {"success": False, "error": "Paystack returned an incomplete checkout response."}
        logger.info("Paystack checkout initialized. Reference=%s", reference)
        return {"success": True, "data": transaction_data}
    except requests.RequestException:
        logger.exception("Paystack initialization request failed. Reference=%s", reference)
        return {"success": False, "error": "Could not contact Paystack."}


def verify_paystack_payment(reference):
    secret_key = getattr(settings, "PAYSTACK_SECRET_KEY", "")
    if not secret_key:
        logger.error("Paystack secret key is not configured.")
        return {"success": False, "error": "Paystack is not configured."}
    reference = str(reference or "").strip()
    if not reference:
        return {"success": False, "error": "Transaction reference is missing."}
    url = f"{settings.PAYSTACK_BASE_URL}/transaction/verify/{reference}"
    headers = {"Authorization": f"Bearer {secret_key}", "Content-Type": "application/json"}
    try:
        response = requests.get(url, headers=headers, timeout=30)
        response.raise_for_status()
        result = response.json()
        if not result.get("status"):
            logger.warning("Paystack verification unsuccessful. Reference=%s", reference)
            return {"success": False, "error": result.get("message", "Transaction verification failed."), "data": result}
        transaction_data = result.get("data", {})
        if not isinstance(transaction_data, dict):
            return {"success": False, "error": "Invalid Paystack verification response."}
        logger.info("Paystack transaction verified. Reference=%s Status=%s", reference, transaction_data.get("status"))
        return {"success": True, "data": transaction_data}
    except requests.RequestException:
        logger.exception("Paystack verification request failed. Reference=%s", reference)
        return {"success": False, "error": "Could not verify payment with Paystack."}
    except (ValueError, TypeError):
        logger.exception("Invalid Paystack verification response. Reference=%s", reference)
        return {"success": False, "error": "Invalid response from Paystack."}