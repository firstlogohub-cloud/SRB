import json
import base64
from lxml import etree
from invoicing.models import ZatcaConfig
from .api_helper import api_helper
from .invoice_helper import invoice_helper
from .einvoice_signer import einvoice_signer
from django.apps import apps
from decimal import Decimal
import os


class MockProduct:
    """Mock product for testing"""
    def __init__(self, name, quantity, sale_price, price_after_discount):
        self.product_name = name
        self.quantity = quantity
        self.sale_price = Decimal(str(sale_price))
        self.price_after_discount = Decimal(str(price_after_discount))


class MockService:
    """Mock service for testing"""
    def __init__(self, name, quantity, sale_price, price_after_discount):
        self.service_name = name
        self.quantity = quantity
        self.sale_price = Decimal(str(sale_price))
        self.price_after_discount = Decimal(str(price_after_discount))


class MockOrderProductSet:
    """Mock QuerySet for products"""
    def __init__(self, products):
        self._products = products
    
    def all(self):
        return self._products


class MockOrderServiceSet:
    """Mock QuerySet for services"""
    def __init__(self, services):
        self._services = services
    
    def all(self):
        return self._services


class MockOrder:
    """Mock order with products and services"""
    def __init__(self, products=None, services=None):
        self.orderproduct_set = MockOrderProductSet(products or [])
        self.orderservice_set = MockOrderServiceSet(services or [])


class MockSalon:
    """Mock salon data"""
    def __init__(self):
        self.name = "Test Salon LTD"
        self.tax_number = "399999999900003"
        self.cr_number = "1010010000"


class MockBranch:
    """Mock branch data"""
    def __init__(self, salon):
        self.salon = salon
        self.name = "Main Branch"
        self.street_name = "Prince Sultan Street"
        self.building_number = "2322"
        self.city_name = "Riyadh"
        self.city_subdivision = "Al-Murabba"
        self.postal_code = "23333"
        self.country_code = "SA"
        self.location = "RRRD2929"


def run_reporting():
    """
    B2C-only reporting flow with FIXED parameters
    """
    print("\n" + "="*60)
    print("Running B2C Simplified Invoice Reporting...")
    print("="*60 + "\n")

    # ---------------------------------------------------------
    # 1. Load ZATCA config
    # ---------------------------------------------------------
    config = (
        ZatcaConfig.objects
        .filter(is_active=True)
        .order_by('-id')
        .first()
    )
    if not config:
        raise Exception("ZATCA configuration not found. Complete onboarding first.")

    print(f"✓ Loaded ZATCA config (ID: {config.id})")

    # ---------------------------------------------------------
    # 2. Extract certificate info
    # ---------------------------------------------------------
    private_key = config.private_key_pem
    x509_certificate_content = base64.b64decode(config.csid).decode("utf-8")
    
    print(f"✓ Certificate loaded (length: {len(x509_certificate_content)})")

    # ---------------------------------------------------------
    # 3. Load invoice XML template
    # ---------------------------------------------------------
    invoicing_app = apps.get_app_config('invoicing')
    xml_template_path = os.path.join(invoicing_app.path, 'inv_template', 'invoice.xml')
    
    parser = etree.XMLParser(remove_blank_text=False)
    base_document = etree.parse(xml_template_path, parser)
    
    print(f"✓ Invoice template loaded from: {xml_template_path}")

    # ---------------------------------------------------------
    # 4. Create mock data (matching your template invoice)
    # ---------------------------------------------------------
    mock_salon = MockSalon()
    mock_branch = MockBranch(mock_salon)
    
    # Create products matching your template amounts
    # Line 1: 33 units × 3.00 SAR = 99.00 SAR (net)
    # Line 2: 3 units × 34.00 SAR = 102.00 SAR (net)
    mock_products = [
        MockProduct(
            name="كتاب",  # Book
            quantity=33,
            sale_price=3.00,
            price_after_discount=99.00
        ),
        MockProduct(
            name="قلم",  # Pen
            quantity=3,
            sale_price=34.00,
            price_after_discount=102.00
        )
    ]
    
    mock_order = MockOrder(products=mock_products, services=[])
    
    print(f"✓ Mock order created with {len(mock_products)} products")

    # ---------------------------------------------------------
    # 5. Prepare simplified invoice
    # ---------------------------------------------------------
    icv = 1
    pih = "NWZlY2ViNjZmZmM4NmYzOGQ5NTI3ODZjNmQ2OTZjNzljMmRiYzIzOWRkNGU5MWI0NjcyOWQ3M2EyN2ZiNTdlOQ=="  # From template
    
    print(f"\nInvoice Parameters:")
    print(f"  - ICV: {icv}")
    print(f"  - PIH: {pih[:20]}...")
    print(f"  - Type: Simplified (0200000)")
    
    new_doc = invoice_helper.modify_xml(
        base_document=base_document,
        invoice_id="SME00010",          # ✓ Matches template
        invoice_type_codename="0200000", # ✓ Simplified B2C
        invoice_type_code_value="388",   # ✓ Invoice type
        icv=icv,
        pih=pih,
        instruction_note="ABC",          # ✓ From template
        order=mock_order,                # ✓ Now provided
        branch=mock_branch               # ✓ Now provided
    )
    
    print(f"✓ Invoice XML modified")

    # ---------------------------------------------------------
    # 6. Sign invoice
    # ---------------------------------------------------------
    print("\nSigning invoice...")
    
    json_payload = einvoice_signer.get_request_api(
        new_doc,
        x509_certificate_content,
        private_key
    )
    
    payload_dict = json.loads(json_payload)
    print(f"✓ Invoice signed")
    print(f"  - Invoice Hash: {payload_dict.get('invoiceHash', '')[:20]}...")
    print(f"  - UUID: {payload_dict.get('uuid', '')}")

    # ---------------------------------------------------------
    # 7. REPORT to ZATCA
    # ---------------------------------------------------------
    print("\n" + "-"*60)
    print("Sending to ZATCA Reporting API...")
    print("-"*60)
    
    try:
        response = api_helper.invoice_reporting(config, json_payload)
        decoded = json.loads(response)
        
        print("\n" + "="*60)
        print("ZATCA Response:")
        print("="*60)
        print(json.dumps(decoded, indent=2))
        
        # Check status
        if decoded.get("reportingStatus") == "REPORTED":
            print("\n✅ SUCCESS: Invoice reported successfully!")
            
            # Extract PIH for next invoice
            if "clearedInvoice" in decoded:
                next_pih = invoice_helper.extract_invoice_hash_and_base64_qr_code(
                    decoded["clearedInvoice"]
                )[0]
                print(f"\n📋 Next PIH: {next_pih[:30]}...")
        else:
            print("\n❌ FAILED: Reporting unsuccessful")
            
            # Show validation details
            if "validationResults" in decoded:
                vr = decoded["validationResults"]
                
                if vr.get("errorMessages"):
                    print("\n🔴 Errors:")
                    for err in vr["errorMessages"]:
                        print(f"  - [{err['code']}] {err['message']}")
                
                if vr.get("warningMessages"):
                    print("\n🟡 Warnings:")
                    for warn in vr["warningMessages"]:
                        print(f"  - [{warn['code']}] {warn['message']}")
                
                if vr.get("infoMessages"):
                    print("\n🔵 Info:")
                    for info in vr["infoMessages"]:
                        print(f"  - [{info['code']}] {info['message']}")
        
    except json.JSONDecodeError as e:
        print(f"\n❌ Invalid JSON response from ZATCA:")
        print(response)
        raise
    except Exception as e:
        print(f"\n❌ Error during reporting: {str(e)}")
        raise
    
    print("\n" + "="*60 + "\n")


# For testing compliance checks (3 invoices)
def run_compliance_checks():
    """
    Submit 3 dummy invoices for compliance validation:
    1. Simplified Invoice
    2. Simplified Debit Note
    3. Simplified Credit Note
    """
    print("\n" + "="*60)
    print("Running Compliance Checks (3 Invoices)")
    print("="*60 + "\n")
    
    config = ZatcaConfig.objects.filter(is_active=True).order_by('-id').first()
    if not config:
        raise Exception("ZATCA configuration not found.")
    
    # Setup
    private_key = config.private_key_pem
    x509_certificate_content = base64.b64decode(config.csid).decode("utf-8")
    
    invoicing_app = apps.get_app_config('invoicing')
    xml_template_path = os.path.join(invoicing_app.path, 'inv_template', 'invoice.xml')
    parser = etree.XMLParser(remove_blank_text=False)
    
    mock_salon = MockSalon()
    mock_branch = MockBranch(mock_salon)
    mock_products = [
        MockProduct("Test Product", 1, 100.00, 100.00)
    ]
    mock_order = MockOrder(products=mock_products)
    
    invoices = [
        {
            "id": "COMP-INV-001",
            "type_name": "0200000",  # Simplified
            "type_code": "388",      # Invoice
            "icv": 1,
            "note": "Compliance Test Invoice"
        },
        {
            "id": "COMP-DBN-001",
            "type_name": "0200000",  # Simplified
            "type_code": "383",      # Debit Note
            "icv": 2,
            "note": "Compliance Test Debit Note"
        },
        {
            "id": "COMP-CRN-001",
            "type_name": "0200000",  # Simplified
            "type_code": "381",      # Credit Note
            "icv": 3,
            "note": "Compliance Test Credit Note"
        }
    ]
    
    pih = "NWZlY2ViNjZmZmM4NmYzOGQ5NTI3ODZjNmQ2OTZjNzljMmRiYzIzOWRkNGU5MWI0NjcyOWQ3M2EyN2ZiNTdlOQ=="
    
    for idx, inv_data in enumerate(invoices, 1):
        print(f"\n{'='*60}")
        print(f"Invoice {idx}/3: {inv_data['note']}")
        print(f"{'='*60}")
        
        base_document = etree.parse(xml_template_path, parser)
        
        new_doc = invoice_helper.modify_xml(
            base_document=base_document,
            invoice_id=inv_data["id"],
            invoice_type_codename=inv_data["type_name"],
            invoice_type_code_value=inv_data["type_code"],
            icv=inv_data["icv"],
            pih=pih,
            instruction_note=inv_data["note"],
            order=mock_order,
            branch=mock_branch
        )
        
        json_payload = einvoice_signer.get_request_api(
            new_doc,
            x509_certificate_content,
            private_key
        )
        
        try:
            response = api_helper.compliance_checks(config, json_payload)
            decoded = json.loads(response)
            
            print(f"\nResponse:")
            print(json.dumps(decoded, indent=2))
            
            if decoded.get("validationResults", {}).get("status") == "PASS":
                print(f"\n✅ Invoice {idx} PASSED compliance")
                
                # Update PIH for next invoice
                if "clearedInvoice" in decoded:
                    pih = invoice_helper.extract_invoice_hash_and_base64_qr_code(
                        decoded["clearedInvoice"]
                    )[0]
            else:
                print(f"\n❌ Invoice {idx} FAILED compliance")
                
        except Exception as e:
            print(f"\n❌ Error: {str(e)}")
    
    print(f"\n{'='*60}")
    print("Compliance checks completed")
    print(f"{'='*60}\n")