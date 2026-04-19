"""
ZATCA E-Invoicing Onboarding Service
ECDSA prime256v1 (SECP256R1) COMPLIANT
ASN.1 SAFE CSR
"""

import base64
import json
import uuid
import logging
import os

from django.apps import apps
from lxml import etree

from invoicing.services.crypto import Csr_Generator
from invoicing.models import ZatcaConfig
from invoicing.services.api_helper import api_helper
from invoicing.services.invoice_helper import invoice_helper
from invoicing.services.einvoice_signer import einvoice_signer
from invoicing.services.dummy_order_helper import DummyOrder
from main.models import Branch
from cryptography.hazmat.primitives import serialization, hashes


logger = logging.getLogger(__name__)


# ============================================================================
# MAIN ONBOARDING FLOW
# ============================================================================

def run_simulation_onboarding(request, otp):
    otp = request.POST.get("otp", "").strip()

    # Tenant = Salon
    salon = request.tenant
    user_branch = request.session["branch_id"]
    branch = Branch.objects.get(id=user_branch)

    # Generate GUID
    device_guid = str(uuid.uuid4()).upper()

    # Build csr_config
    csr_config = {
        "csr.common.name": f"SRBSYS-{device_guid[:9]}-{salon.tax_number}",
        "csr.serial.number": f"1-SRBSYS|2-{salon.tax_number}|3-{device_guid}",
        "csr.organization.identifier": salon.tax_number,
        "csr.organization.unit.name": branch.name,
        "csr.organization.name": salon.name,
        "csr.country.name": "SA",
        "csr.invoice.type": "0100",
        "csr.location.address": branch.location or "RRRD2929",
        "csr.industry.business.category": "Beauty Salons",
    }

    # Generate CSR + private key (base64 DER)
    csr_gen = Csr_Generator(csr_config, environment_type="Production") #Simulation
    private_key_b64, csr_b64 = csr_gen.generate_csr()

# Convert base64 DER → PEM
    private_key_der = base64.b64decode(private_key_b64)
    private_key = serialization.load_der_private_key(private_key_der, password=None)

    pem_private_key = private_key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.TraditionalOpenSSL,
        serialization.NoEncryption()
    ).decode()


    cert_info = {
        "csr": csr_b64,
        "OTP": otp,
        # "complianceCsidUrl": "https://gw-fatoora.zatca.gov.sa/e-invoicing/simulation/compliance",
        "complianceCsidUrl": "https://gw-fatoora.zatca.gov.sa/e-invoicing/core/compliance",
    }

    # Call ZATCA API
    response = api_helper.compliance_csid(cert_info)

    # Try to parse JSON (ZATCA success)
    parsed = json.loads(response)

    print("=== RAW ZATCA CSID RESPONSE ===")
    print(json.dumps(parsed, indent=4))


    # Only now fetch/create config and save everything
    config, _ = ZatcaConfig.objects.get_or_create(is_active=True)

    config.otp = otp
    config.device_id = device_guid
    # config.private_key_pem = private_key_b64
    config.private_key_pem = pem_private_key
    config.csr_pem = base64.b64decode(csr_b64).decode("utf-8")

    config.csid = parsed.get("binarySecurityToken", "")
    config.secret = parsed.get("secret", "")
    config.compliance_request_id = parsed.get("requestID", "")
    config.onboarding_status = "submitted"
    config.last_error = None
    config.save()

    logger.info("✓ Compliance CSID received")

    # ------------------------------------------------------------------
    # STEP 2: Submit compliance invoices (using dummy_order_helper flow)
    # ------------------------------------------------------------------

    compliance_result = submit_compliance_invoices(request, config, salon, branch)
    print("=== ZATCA COMPLIANCE RESPONSE ===")
    print(json.dumps(compliance_result, indent=4))


    if not compliance_result["all_passed"]:
        logger.warning("⚠ Compliance invoices failed")
        return {
            "success": False,
            "error": "Compliance invoices did not all pass",
            "details": compliance_result["details"],
        }

    logger.info("✓ All compliance invoices passed")

    # ------------------------------------------------------------------
    # STEP 3: Production CSID
    # ------------------------------------------------------------------

    prod_response = api_helper.production_csid(config)
    prod = json.loads(prod_response)
    print("=== ZATCA PRODUCTION CSID RESPONSE ===")
    print(json.dumps(prod, indent=4))


    config.production_csid = prod["binarySecurityToken"]
    config.production_secret = prod["secret"]
    config.onboarding_status = "approved"
    config.save()

    logger.info("✓ Production CSID approved")

    return {
        "success": True,
        "status": "approved",
        "production_csid": config.production_csid,
        "production_secret": config.production_secret,
    }


# ============================================================================
# COMPLIANCE INVOICES (USING DUMMY ORDER + modify_xml FLOW)
# ============================================================================


def submit_compliance_invoices(request, config, salon, branch):
    results = []
    all_passed = True

    # Load invoice XML template once (same as reporting flow)
    invoicing_app = apps.get_app_config("invoicing")
    xml_template_path = os.path.join(invoicing_app.path, "inv_template", "invoice.xml")

    parser = etree.XMLParser(remove_blank_text=False)
    base_document = etree.parse(xml_template_path, parser)

    # Certificate formats (same style as reporting)
    certificate_pem = base64.b64decode(config.csid).decode("utf-8")
    certificate_base64 = config.csid
    private_key_pem = config.private_key_pem
    cert_info = {}

    # ICV/PIH chain for compliance
    invoice_cases = [
        {
            "name": "Simplified Tax Invoice",
            "type_code": "388",
            "icv": 1,
            "pih": "NWZlY2ViNjZmZmM4NmYzOGQ5NTI3ODZjNmQ2OTZjYzljOTAwOTM5OGE5OTljY2FmZmQ4Y2I0YjY5OTI3OTU=",
            "instruction_note": "",
        },
        {
            "name": "Credit Note",
            "type_code": "381",
            "icv": 2,
            "pih": None,
            "instruction_note": "Credit note for previous invoice",
        },
        {
            "name": "Debit Note",
            "type_code": "383",
            "icv": 3,
            "pih": None,
            "instruction_note": "Debit note for previous invoice",
        },
    ]

    previous_hash = None

    for case in invoice_cases:
        try:
            logger.info(f"Submitting compliance invoice: {case['name']}")

            # ---------------------------------------------------------
            # 1️⃣ Build DummyOrder (lines, totals, branch, etc.)
            # ---------------------------------------------------------
            dummy_order = DummyOrder(
                request=request,
                order_id=case["icv"],
                description=case["name"],
                base_document=base_document,
                certificate_pem=certificate_pem,
                private_key_pem=private_key_pem,
                cert_info=cert_info,
                type_code=case["type_code"],
                instruction_note=case["instruction_note"],
                certificate_base64=certificate_base64,
                with_product=True,
                with_service=False,
            )

            # ---------------------------------------------------------
            # 2️⃣ Re-run modify_xml with correct ICV/PIH chain
            # ---------------------------------------------------------
            xml_doc = invoice_helper.modify_xml(
                base_document,
                invoice_id=dummy_order.invoice_number,
                invoice_type_codename="0200000",
                invoice_type_code_value=str(case["type_code"]),
                icv=case["icv"],
                pih=previous_hash or case["pih"] or "0",
                instruction_note=case["instruction_note"],
                order=dummy_order,
                branch=dummy_order.branch,
            )

            # ---------------------------------------------------------
            # 3️⃣ Sign invoice (UBL + XAdES + QR)
            # ---------------------------------------------------------
            signed_payload = einvoice_signer.get_request_api(
                xml_doc,
                certificate_pem,
                private_key_pem,
            )

            signed_json = json.loads(signed_payload)
            previous_hash = signed_json["invoiceHash"]

            # ---------------------------------------------------------
            # 4️⃣ Call compliance_checks (onboarding endpoint)
            # ---------------------------------------------------------
            response = api_helper.compliance_checks(
                # {
                #     "binarySecurityToken": certificate_base64,
                #     "secret": getattr(config, "secret", ""),
                # },
                config,
                signed_payload,
            )

            decoded = json.loads(response)
            validation = decoded.get("validationResults", {}) or {}
            errors = validation.get("errorMessages") or []
            passed = len(errors) == 0
            all_passed &= passed

            results.append(
                {
                    "invoice": case["name"],
                    "passed": passed,
                    "response": decoded,
                }
            )

        except Exception as e:
            all_passed = False
            logger.exception(f"Exception during {case['name']}")
            results.append(
                {
                    "invoice": case["name"],
                    "passed": False,
                    "error": str(e),
                }
            )

    return {
        "all_passed": all_passed,
        "details": results,
    }

