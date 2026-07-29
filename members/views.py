from django.shortcuts import render, redirect
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.password_validation import validate_password
from django.contrib import messages
from django.utils.http import url_has_allowed_host_and_scheme
from django.core import signing
from django.core.exceptions import ValidationError
from django.core.mail import send_mail
from django.utils import timezone
from django.utils.translation import get_language
from django.http import HttpResponseRedirect
from django.contrib.auth.hashers import check_password, make_password
from tenants.models import Salon
from clients.models import Domain
from django_tenants.utils import schema_context
from django.db import transaction, connection
from django_tenants.utils import schema_exists
from django.conf import settings
from .models import CustomUser
import re
import requests
import logging


PASSWORD_RESET_SESSION_KEY = "password_reset_otp"
PASSWORD_RESET_TTL_SECONDS = 10 * 60
PASSWORD_RESET_MAX_ATTEMPTS = 5
PASSWORD_RESET_DELIVERY_EMAIL = "email"
PASSWORD_RESET_DELIVERY_WHATSAPP = "whatsapp"

logger = logging.getLogger(__name__)


def auth_copy(ar_text, en_text):
    return ar_text if (get_language() or "").startswith("ar") else en_text


def login_identifier_variants(identifier):
    identifier = (identifier or "").strip()
    if not identifier:
        return []

    variants = [identifier]
    digits = re.sub(r"\D", "", identifier)
    if digits and "@" not in identifier:
        variants.append(digits)
        if digits.startswith("00"):
            digits = digits[2:]
            variants.append(digits)

        if digits.startswith("966") and len(digits) >= 12:
            local_number = digits[3:]
            variants.extend([local_number, f"0{local_number}", f"+{digits}"])
        elif digits.startswith("0") and len(digits) >= 10:
            national_number = digits[1:]
            variants.extend([national_number, f"966{national_number}", f"+966{national_number}"])
        elif digits.startswith("5") and len(digits) == 9:
            variants.extend([f"0{digits}", f"966{digits}", f"+966{digits}"])

    return list(dict.fromkeys(variants))


def login_username_from_identifier(identifier):
    identifier = (identifier or "").strip()
    if not identifier:
        return None

    user = CustomUser.objects.filter(email__iexact=identifier).first()
    for variant in login_identifier_variants(identifier):
        if user:
            break
        user = CustomUser.objects.filter(phone=variant).first()
        if not user:
            user = CustomUser.objects.filter(username__iexact=variant).first()

    return user.username if user else identifier


def user_from_login_identifier(identifier):
    identifier = (identifier or "").strip()
    if not identifier:
        return None

    user = CustomUser.objects.filter(email__iexact=identifier, is_active=True).first()
    for variant in login_identifier_variants(identifier):
        if user:
            break
        user = CustomUser.objects.filter(phone=variant, is_active=True).first()
        if not user:
            user = CustomUser.objects.filter(username__iexact=variant, is_active=True).first()
    return user


def mask_email(email):
    name, _, domain = (email or "").partition("@")
    if not name or not domain:
        return email
    visible = name[:2] if len(name) > 2 else name[:1]
    return f"{visible}***@{domain}"


def phone_for_password_reset(user):
    candidates = [user.phone, user.username]
    for candidate in candidates:
        digits = re.sub(r"\D", "", candidate or "")
        if digits:
            return normalize_whatsapp_phone(digits)
    return ""


def normalize_whatsapp_phone(phone):
    phone = re.sub(r"\D", "", phone or "")
    if phone.startswith("00"):
        phone = phone[2:]

    country_code = getattr(settings, "WHATSAPP_OTP_DEFAULT_COUNTRY_CODE", "966")
    if phone.startswith("0") and country_code:
        return f"{country_code}{phone[1:]}"
    if country_code and len(phone) == 9 and phone.startswith("5"):
        return f"{country_code}{phone}"
    return phone


def normalize_twilio_whatsapp_phone(phone):
    normalized = normalize_whatsapp_phone(phone)
    if normalized.startswith("+"):
        return f"whatsapp:{normalized}"
    return f"whatsapp:+{normalized}"


def mask_phone(phone):
    if not phone:
        return phone
    if len(phone) <= 4:
        return "*" * len(phone)
    return f"{phone[:4]}***{phone[-2:]}"


def generate_password_reset_otp():
    return CustomUser.objects.make_random_password(length=6, allowed_chars="0123456789")


def email_delivery_is_configured():
    backend = getattr(settings, "EMAIL_BACKEND", "")
    non_delivery_backends = {
        "django.core.mail.backends.console.EmailBackend",
        "django.core.mail.backends.dummy.EmailBackend",
        "django.core.mail.backends.locmem.EmailBackend",
        "django.core.mail.backends.filebased.EmailBackend",
    }
    return backend and backend not in non_delivery_backends


def save_password_reset_otp(request, user, otp):
    request.session[PASSWORD_RESET_SESSION_KEY] = {
        "user_id": user.id,
        "otp_hash": make_password(otp),
        "expires_at": int(timezone.now().timestamp()) + PASSWORD_RESET_TTL_SECONDS,
        "attempts": 0,
        "verified": False,
    }
    request.session.modified = True


def password_reset_state(request):
    state = request.session.get(PASSWORD_RESET_SESSION_KEY)
    if not state:
        return None

    if int(timezone.now().timestamp()) > state.get("expires_at", 0):
        request.session.pop(PASSWORD_RESET_SESSION_KEY, None)
        request.session.modified = True
        return None
    return state


def send_password_reset_otp(user, otp):
    if not email_delivery_is_configured():
        raise ValueError(auth_copy(
            "إرسال البريد الإلكتروني الحقيقي غير مضبوط. يرجى ضبط SMTP أولاً.",
            "Real email delivery is not configured. Please configure SMTP first.",
        ))

    subject = auth_copy("رمز تغيير كلمة المرور في SRB", "SRB password reset code")
    message = auth_copy(
        f"رمز تغيير كلمة المرور الخاص بك هو: {otp}\n\nهذا الرمز صالح لمدة 10 دقائق.",
        f"Your SRB password reset code is: {otp}\n\nThis code expires in 10 minutes.",
    )
    sent_count = send_mail(
        subject,
        message,
        getattr(settings, "DEFAULT_FROM_EMAIL", None),
        [user.email],
        fail_silently=False,
    )
    if sent_count < 1:
        raise ValueError(auth_copy(
            "لم يتم إرسال رمز التحقق عبر البريد الإلكتروني.",
            "The password reset code was not sent by email.",
        ))


def whatsapp_otp_config_for_user(user):
    phone_number_id = getattr(settings, "WHATSAPP_OTP_PHONE_NUMBER_ID", "")
    access_token = getattr(settings, "WHATSAPP_OTP_ACCESS_TOKEN", "")

    if phone_number_id and access_token:
        return phone_number_id, access_token

    tenant = getattr(user, "user_salon", None)
    if tenant:
        try:
            config = tenant.whatsapp_business_config
        except Exception:
            config = None
        if config and config.is_active:
            return config.phone_number_id, config.access_token

    return "", ""


def twilio_whatsapp_otp_config():
    account_sid = getattr(settings, "TWILIO_ACCOUNT_SID", "")
    auth_token = getattr(settings, "TWILIO_AUTH_TOKEN", "")
    from_phone = getattr(settings, "TWILIO_WHATSAPP_FROM", "")
    return account_sid, auth_token, from_phone


def cartat_whatsapp_otp_config():
    access_token = getattr(settings, "CARTAT_ACCESS_TOKEN", "")
    endpoint = getattr(settings, "CARTAT_TEXT_ENDPOINT", "https://api.cartat.net/message/text")
    return access_token, endpoint


def normalize_cartat_whatsapp_phone(phone):
    normalized = normalize_whatsapp_phone(phone)
    return normalized.lstrip("+")


def send_password_reset_twilio_whatsapp_otp(user, otp):
    from twilio.rest import Client

    to_phone = phone_for_password_reset(user)
    if not to_phone:
        raise ValueError(auth_copy("لا يوجد رقم جوال صالح لهذا الحساب.", "This account does not have a valid phone number."))

    account_sid, auth_token, from_phone = twilio_whatsapp_otp_config()
    if not account_sid or not auth_token or not from_phone:
        raise ValueError(auth_copy("إعدادات Twilio WhatsApp غير مكتملة.", "Twilio WhatsApp settings are not configured."))

    if not from_phone.startswith("whatsapp:"):
        from_phone = normalize_twilio_whatsapp_phone(from_phone)

    to_whatsapp = normalize_twilio_whatsapp_phone(to_phone)
    message_body = auth_copy(
        f"رمز تغيير كلمة المرور الخاص بك في SRB هو: {otp}\nهذا الرمز صالح لمدة 10 دقائق.",
        f"Your SRB password reset code is: {otp}\nThis code expires in 10 minutes.",
    )
    client = Client(account_sid, auth_token)
    client.messages.create(
        from_=from_phone,
        to=to_whatsapp,
        body=message_body,
    )
    return to_phone


def send_password_reset_cartat_whatsapp_otp(user, otp):
    to_phone = phone_for_password_reset(user)
    if not to_phone:
        raise ValueError(auth_copy("لا يوجد رقم جوال صالح لهذا الحساب.", "This account does not have a valid phone number."))

    access_token, endpoint = cartat_whatsapp_otp_config()
    if not access_token or not endpoint:
        raise ValueError(auth_copy("إعدادات Cartat WhatsApp غير مكتملة.", "Cartat WhatsApp settings are not configured."))

    message_body = auth_copy(
        f"رمز تغيير كلمة المرور الخاص بك في SRB هو: {otp}\nهذا الرمز صالح لمدة 10 دقائق.",
        f"Your SRB password reset code is: {otp}\nThis code expires in 10 minutes.",
    )
    payload = {
        "number": normalize_cartat_whatsapp_phone(to_phone),
        "message": message_body,
    }
    headers = {
        "Accept": "application/json",
        "Content-Type": "application/json",
        "Authorization": f"Bearer {access_token}",
    }
    response = requests.post(endpoint, json=payload, headers=headers, timeout=15)
    logger.info(
        "Cartat WhatsApp OTP response status=%s to=%s body=%s",
        response.status_code,
        mask_phone(to_phone),
        response.text[:500],
    )
    try:
        response_data = response.json()
    except ValueError:
        response_data = {}
    if response.status_code >= 400:
        raise ValueError(auth_copy(
            "تعذر إرسال رمز التحقق عبر Cartat WhatsApp.",
            f"Could not send the Cartat WhatsApp OTP: {response.status_code} {response.text}",
        ))
    if response_data.get("status") == "fail":
        error_message = response_data.get("message") or response.text
        raise ValueError(auth_copy(
            f"تعذر إرسال رمز التحقق عبر Cartat WhatsApp: {error_message}",
            f"Could not send the Cartat WhatsApp OTP: {error_message}",
        ))
    return to_phone


def send_password_reset_whatsapp_otp(user, otp):
    local_send_allowed = getattr(settings, "WHATSAPP_OTP_ALLOW_LOCAL_SEND", False)
    if not getattr(settings, "IS_PRODUCTION", True) and not local_send_allowed:
        raise ValueError(auth_copy("إرسال واتساب الحقيقي متوقف في البيئة المحلية.", "Real WhatsApp sending is disabled locally."))

    provider = getattr(settings, "WHATSAPP_OTP_PROVIDER", "meta").lower()
    if provider == "twilio":
        return send_password_reset_twilio_whatsapp_otp(user, otp)
    if provider == "cartat":
        return send_password_reset_cartat_whatsapp_otp(user, otp)

    to_phone = phone_for_password_reset(user)
    if not to_phone:
        raise ValueError(auth_copy("لا يوجد رقم جوال صالح لهذا الحساب.", "This account does not have a valid phone number."))

    phone_number_id, access_token = whatsapp_otp_config_for_user(user)
    if not phone_number_id or not access_token:
        raise ValueError(auth_copy("إعدادات واتساب غير مكتملة.", "WhatsApp settings are not configured."))

    template_name = getattr(settings, "WHATSAPP_OTP_TEMPLATE_NAME", "password_reset_otp")
    template_language = getattr(settings, "WHATSAPP_OTP_TEMPLATE_LANGUAGE", "ar")
    base_url = getattr(settings, "WHATSAPP_API_BASE_URL", "https://graph.facebook.com/v22.0")
    url = f"{base_url}/{phone_number_id}/messages"
    payload = {
        "messaging_product": "whatsapp",
        "to": to_phone,
        "type": "template",
        "template": {
            "name": template_name,
            "language": {"code": template_language},
            "components": [
                {
                    "type": "body",
                    "parameters": [{"type": "text", "text": otp}],
                }
            ],
        },
    }
    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json",
    }
    response = requests.post(url, json=payload, headers=headers, timeout=15)
    if response.status_code >= 400:
        raise ValueError(response.text)
    return to_phone


def forgot_password_request(request):
    if request.method == "POST":
        user = user_from_login_identifier(request.POST.get("identifier"))
        delivery_method = request.POST.get("delivery_method") or PASSWORD_RESET_DELIVERY_EMAIL
        if not user:
            messages.error(request, auth_copy("لم يتم العثور على حساب نشط.", "No active account was found."))
            return render(request, "authenticate/forgot_password.html")

        if delivery_method == PASSWORD_RESET_DELIVERY_EMAIL:
            if not user.email:
                messages.error(request, auth_copy("هذا الحساب لا يحتوي على بريد إلكتروني.", "This account does not have an email address."))
                return render(request, "authenticate/forgot_password.html")
        else:
            if not phone_for_password_reset(user):
                messages.error(request, auth_copy("هذا الحساب لا يحتوي على رقم جوال صالح.", "This account does not have a valid phone number."))
                return render(request, "authenticate/forgot_password.html")

        otp = generate_password_reset_otp()

        if delivery_method == PASSWORD_RESET_DELIVERY_EMAIL:
            try:
                send_password_reset_otp(user, otp)
            except Exception as exc:
                messages.error(request, auth_copy(
                    "تعذر إرسال رمز التحقق عبر البريد الإلكتروني. تأكد من إعدادات SMTP ثم حاول مرة أخرى.",
                    "Could not send the email OTP. Please check SMTP settings and try again.",
                ))
                if not getattr(settings, "IS_PRODUCTION", True):
                    messages.info(request, str(exc))
                return render(request, "authenticate/forgot_password.html")

            save_password_reset_otp(request, user, otp)
            messages.success(request, auth_copy(
                f"تم إرسال رمز التحقق إلى {mask_email(user.email)}.",
                f"OTP sent to {mask_email(user.email)}.",
            ))
        else:
            to_phone = phone_for_password_reset(user)
            try:
                sent_to_phone = send_password_reset_whatsapp_otp(user, otp)
                save_password_reset_otp(request, user, otp)
                messages.success(request, auth_copy(
                    f"تم إرسال رمز التحقق عبر واتساب إلى {mask_phone(sent_to_phone)}.",
                    f"OTP sent by WhatsApp to {mask_phone(sent_to_phone)}.",
                ))
            except Exception as exc:
                if (
                    getattr(settings, "IS_PRODUCTION", True)
                    or getattr(settings, "WHATSAPP_OTP_ALLOW_LOCAL_SEND", False)
                ):
                    messages.error(request, auth_copy("تعذر إرسال رمز التحقق عبر واتساب. حاول مرة أخرى لاحقاً.", "Could not send the WhatsApp OTP. Please try again later."))
                    return render(request, "authenticate/forgot_password.html")
                messages.warning(request, auth_copy(
                    f"واتساب غير مفعّل محلياً. استخدم هذا الرمز للاختبار: {otp}",
                    f"WhatsApp is not configured locally. Use this OTP for local testing: {otp}",
                ))
                if to_phone:
                    messages.info(request, auth_copy(
                        f"سيتم الإرسال في الإنتاج إلى {mask_phone(to_phone)} بعد ضبط إعدادات واتساب.",
                        f"In production this will send to {mask_phone(to_phone)} after WhatsApp is configured.",
                    ))

        return redirect("verify_password_reset_otp")

    return render(request, "authenticate/forgot_password.html")


def verify_password_reset_otp(request):
    state = password_reset_state(request)
    if not state:
        messages.error(request, auth_copy("انتهت صلاحية رمز التحقق. اطلب رمزاً جديداً.", "Password reset code expired. Please request a new code."))
        return redirect("forgot_password")

    if request.method == "POST":
        otp = (request.POST.get("otp") or "").strip()
        state["attempts"] = state.get("attempts", 0) + 1

        if state["attempts"] > PASSWORD_RESET_MAX_ATTEMPTS:
            request.session.pop(PASSWORD_RESET_SESSION_KEY, None)
            request.session.modified = True
            messages.error(request, auth_copy("تم إدخال الرمز بشكل خاطئ عدة مرات. اطلب رمزاً جديداً.", "Too many invalid attempts. Please request a new code."))
            return redirect("forgot_password")

        if not check_password(otp, state.get("otp_hash")):
            request.session[PASSWORD_RESET_SESSION_KEY] = state
            request.session.modified = True
            messages.error(request, auth_copy("رمز التحقق غير صحيح.", "Invalid OTP."))
            return render(request, "authenticate/verify_password_reset_otp.html")

        state["verified"] = True
        request.session[PASSWORD_RESET_SESSION_KEY] = state
        request.session.modified = True
        return redirect("reset_password")

    return render(request, "authenticate/verify_password_reset_otp.html")


def reset_password(request):
    state = password_reset_state(request)
    if not state or not state.get("verified"):
        messages.error(request, auth_copy("يرجى تأكيد رمز التحقق أولاً.", "Please verify the OTP first."))
        return redirect("forgot_password")

    try:
        user = CustomUser.objects.get(id=state["user_id"], is_active=True)
    except CustomUser.DoesNotExist:
        request.session.pop(PASSWORD_RESET_SESSION_KEY, None)
        messages.error(request, auth_copy("لم يتم العثور على حساب نشط.", "No active account was found."))
        return redirect("forgot_password")

    if request.method == "POST":
        password1 = request.POST.get("password1") or ""
        password2 = request.POST.get("password2") or ""

        if password1 != password2:
            messages.error(request, auth_copy("كلمتا المرور غير متطابقتين.", "Passwords do not match."))
            return render(request, "authenticate/reset_password.html")

        try:
            validate_password(password1, user=user)
        except ValidationError as exc:
            for error in exc.messages:
                messages.error(request, error)
            return render(request, "authenticate/reset_password.html")

        user.set_password(password1)
        user.save(update_fields=["password"])
        request.session.pop(PASSWORD_RESET_SESSION_KEY, None)
        request.session.modified = True
        messages.success(request, auth_copy("تم تغيير كلمة المرور بنجاح. يرجى تسجيل الدخول.", "Password changed successfully. Please sign in."))
        return redirect("login")

    return render(request, "authenticate/reset_password.html")


def tenant_redirect_url(request, tenant, path="/branches_list/"):
    if is_tunnel_request(request):
        ensure_local_tenant_domain(tenant, request.get_host().split(":")[0].lower())
        return request.build_absolute_uri(path)

    if not is_local_request(request) and getattr(settings, "IS_PRODUCTION", True):
        domain = tenant.domains.filter(is_primary=True).first()
        if domain:
            return f"http://{domain.domain}{path}"
        return None

    suffix = getattr(settings, "LOCAL_TENANT_DOMAIN_SUFFIX", "localhost")
    host = request.get_host()
    port = host.rsplit(":", 1)[1] if ":" in host else ""
    port_part = f":{port}" if port else ""
    local_domain = f"{tenant.schema_name}.{suffix}"
    ensure_local_tenant_domain(tenant, local_domain)
    return f"http://{local_domain}{port_part}{path}"


def is_local_request(request):
    host = request.get_host().split(":")[0].strip("[]").lower()
    local_suffix = getattr(settings, "LOCAL_TENANT_DOMAIN_SUFFIX", "localhost")
    return (
        host in {"localhost", "127.0.0.1", "0.0.0.0", "::1", local_suffix}
        or host.endswith(".localhost")
        or host.endswith(f".{local_suffix}")
    )


def is_tunnel_request(request):
    host = request.get_host().split(":")[0].strip("[]").lower()
    suffixes = getattr(
        settings,
        "LOCAL_TUNNEL_HOST_SUFFIXES",
        (".ngrok-free.dev", ".ngrok.io"),
    )
    return any(host.endswith(suffix) for suffix in suffixes)


def tunnel_absolute_uri(request, path):
    scheme = request.META.get("HTTP_X_FORWARDED_PROTO") or request.scheme
    host = request.get_host()
    return f"{scheme}://{host}{path}"


def public_login_url(request):
    if is_tunnel_request(request):
        return tunnel_absolute_uri(request, "/login_user/")

    if getattr(settings, "IS_PRODUCTION", True):
        return "https://app.srbapp.com/login_user/"

    public_base_url = getattr(settings, "FRONTEND_BASE_URL", "http://localhost:8000")
    return f"{public_base_url.rstrip('/')}/login_user/"


def ensure_local_tenant_domain(tenant, local_domain):
    existing = Domain.objects.filter(domain=local_domain).first()
    if existing:
        if existing.tenant_id != tenant.id:
            existing.tenant = tenant
            existing.save(update_fields=["tenant"])
        return existing
    return Domain.objects.create(domain=local_domain, tenant=tenant, is_primary=False)


def reset_tunnel_domain_to_public(request):
    if not is_tunnel_request(request):
        return

    public_tenant = Salon.objects.filter(schema_name="public").first()
    if public_tenant:
        ensure_local_tenant_domain(public_tenant, request.get_host().split(":")[0].lower())


def local_login_as(request, token):
    if not (is_local_request(request) or is_tunnel_request(request)) and getattr(settings, "IS_PRODUCTION", True):
        return redirect("login")

    try:
        data = signing.loads(token, salt="local-login-as", max_age=120)
        user = CustomUser.objects.get(id=data["user_id"], is_active=True)
    except Exception:
        messages.error(request, auth_copy("رابط الدخول غير صالح.", "Invalid login link."))
        return redirect("login")

    if is_tunnel_request(request) and getattr(user, "user_salon_id", None):
        ensure_local_tenant_domain(user.user_salon, request.get_host().split(":")[0].lower())

    login(request, user)
    next_url = request.GET.get("next") or "/branches_list/"
    if url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}):
        return redirect(next_url)
    return redirect("/branches_list/")


def tenant_select_branch_compat(request, pk):
    if is_tunnel_request(request):
        for tenant in Salon.objects.exclude(schema_name="public"):
            with schema_context(tenant.schema_name):
                if "main_branch" not in connection.introspection.table_names():
                    continue
                from main.models import Branch

                if Branch.objects.filter(id=pk).exists():
                    ensure_local_tenant_domain(tenant, request.get_host().split(":")[0].lower())
                    break

    return redirect(f"/select_branch/{pk}")


def auth_template_context(request):
    language_cookie_name = getattr(settings, "LANGUAGE_COOKIE_NAME", "django_language")
    selected_language = request.COOKIES.get(language_cookie_name) or request.session.get("_language")
    return {"use_english": selected_language == "en"}


def login_user(request):
    if request.method == "POST":
        username = login_username_from_identifier(request.POST.get("username"))
        password = request.POST.get("password")

        user = authenticate(request, username=username, password=password)
        if not user:
            messages.error(request, auth_copy("بيانات الدخول غير صحيحة.", "Invalid credentials."))
            return render(request, "authenticate/login.html", auth_template_context(request))
        
        login(request, user)

        group = user.groups.first().name if user.groups.exists() else None
        next_url = request.POST.get("next") or request.GET.get("next")
        if next_url and (user.is_superuser or group in ["customer", "support"]):
            if url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}):
                return redirect(next_url)

        # Public users → stay in public schema
        if group in ["customer", "support"]:
            return redirect(f"{group}_dashboard")

        # Staff/Admin → must belong to a salon
        tenant = user.user_salon
        if not tenant:
            messages.error(request, auth_copy("لا يوجد صالون مرتبط بهذا الحساب.", "No salon assigned to this account."))
            return redirect("login")

        redirect_url = tenant_redirect_url(request, tenant)
        if not redirect_url:
            messages.error(request, auth_copy("دومين الصالون غير مضبوط.", "Salon domain not configured."))
            return redirect("login")

        # ✅ Redirect to TENANT DOMAIN
        if is_local_request(request) or is_tunnel_request(request):
            if is_tunnel_request(request):
                ensure_local_tenant_domain(tenant, request.get_host().split(":")[0].lower())
                token = signing.dumps({"user_id": user.id}, salt="local-login-as")
                return redirect(
                    tunnel_absolute_uri(request, f"/members/local-login-as/{token}/?next=/branches_list/")
                )

            suffix = getattr(settings, "LOCAL_TENANT_DOMAIN_SUFFIX", "localhost")
            host = request.get_host()
            port = host.rsplit(":", 1)[1] if ":" in host else ""
            port_part = f":{port}" if port else ""
            ensure_local_tenant_domain(tenant, f"{tenant.schema_name}.{suffix}")
            token = signing.dumps({"user_id": user.id}, salt="local-login-as")
            return redirect(
                f"http://{tenant.schema_name}.{suffix}{port_part}/members/local-login-as/{token}/?next=/branches_list/"
            )

        return redirect(redirect_url)

    return render(request, "authenticate/login.html", auth_template_context(request))


def home(request):
    # redirecting users to login page
    return redirect("login")


def logout_user(request):
    if request.user.is_authenticated:
        reset_tunnel_domain_to_public(request)
        logout(request)
        request.session.flush()
    return HttpResponseRedirect(public_login_url(request))
