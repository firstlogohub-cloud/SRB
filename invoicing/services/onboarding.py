import base64
import json
import uuid
from django.shortcuts import render
from django.http import JsonResponse
from .crypto import Csr_Generator
from .api_helper import api_helper
from invoicing.models import ZatcaConfig


def onboarding(request):
    if request.method == "POST":
        otp = request.POST.get("otp", "").strip()

        # Tenant = Salon
        salon = request.tenant
        branch = salon.branch_set.first()

        # Generate GUID
        device_guid = str(uuid.uuid4()).upper()

        # Build csr_config
        csr_config = {
            "csr.common.name": f"TST-{device_guid[:9]}-{salon.tax_number}",
            "csr.serial.number": f"1-TST|2-{salon.tax_number}|3-{device_guid}",
            "csr.organization.identifier": salon.tax_number,
            "csr.organization.unit.name": branch.name,
            "csr.organization.name": salon.name,
            "csr.country.name": "SA",
            "csr.invoice.type": "0100",
            "csr.location.address": branch.location or "RRRD2929",
            "csr.industry.business.category": "Beauty Salons",
        }

        # Generate CSR + private key (base64 DER)
        csr_gen = Csr_Generator(csr_config, environment_type="Simulation") #Simulation, #Production
        private_key_b64, csr_b64 = csr_gen.generate_csr()

        # Build cert_info EXACTLY like ZATCA sample code expects
        cert_info = {
            "csr": csr_b64,
            "OTP": otp,
            # "complianceCsidUrl": "https://gw-fatoora.zatca.gov.sa/e-invoicing/developer-portal/compliance",
            "complianceCsidUrl": "https://gw-fatoora.zatca.gov.sa/e-invoicing/simulation/compliance",
            # "complianceCsidUrl": "https://gw-fatoora.zatca.gov.sa/e-invoicing/core/compliance",
        }

        # Call ZATCA API
        response = api_helper.compliance_csid(cert_info)

        # Try to parse JSON (ZATCA success)
        try:
            parsed = json.loads(response)

            # Only now fetch/create config and save everything
            config, _ = ZatcaConfig.objects.get_or_create(is_active=True)

            config.otp = otp
            config.device_id = device_guid
            config.private_key_pem = private_key_b64
            config.csr_pem = base64.b64decode(csr_b64).decode("utf-8")

            config.csid = parsed.get("binarySecurityToken", "")
            config.secret = parsed.get("secret", "")
            config.compliance_request_id = parsed.get("requestID", "")
            config.onboarding_status = "submitted"
            config.last_error = None
            config.save()

            return JsonResponse({"success": True, "response": parsed})

        except json.JSONDecodeError:
            # ZATCA returned invalid request or HTML
            return JsonResponse({"success": False, "error": response}, status=400)

    return render(request, "onboarding.html")