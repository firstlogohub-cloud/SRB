"""
ZATCA Onboarding Debug Helper

Use this to inspect detailed error information from failed onboarding attempts.
"""

from invoicing.models import ZatcaConfig
import json


def get_latest_error():
    """Get the most recent onboarding error with full details"""
    config = ZatcaConfig.objects.filter(is_active=True).order_by('-id').first()
    
    if not config:
        print("❌ No ZatcaConfig found")
        return
    
    print("="*80)
    print("ZATCA ONBOARDING DEBUG INFO")
    print("="*80)
    print(f"\nConfig ID: {config.id}")
    print(f"Status: {config.onboarding_status}")
    print(f"Created: {config.created_at}")
    print(f"Updated: {config.updated_at}")
    
    if config.device_id:
        print(f"\nDevice ID: {config.device_id}")
    
    if config.compliance_request_id:
        print(f"Compliance Request ID: {config.compliance_request_id}")
    
    print(f"\n{'-'*80}")
    print("LAST ERROR:")
    print(f"{'-'*80}")
    
    if config.last_error:
        print(config.last_error)
    else:
        print("No error recorded")
    
    print(f"\n{'='*80}\n")


def get_all_configs():
    """Get all onboarding configurations"""
    configs = ZatcaConfig.objects.all().order_by('-created_at')
    
    print("="*80)
    print(f"ALL ZATCA CONFIGS (Total: {configs.count()})")
    print("="*80)
    
    for config in configs:
        print(f"\nID: {config.id} | Status: {config.onboarding_status} | Active: {config.is_active}")
        print(f"Created: {config.created_at} | Updated: {config.updated_at}")
        
        if config.last_error:
            error_preview = config.last_error[:100].replace('\n', ' ')
            print(f"Error: {error_preview}...")
        
        print("-" * 80)


def test_invoice_generation():
    """Test invoice generation without submitting to ZATCA"""
    from invoicing.services.zatca_onboarding_service import (
        MockSalon, MockBranch, MockProduct, MockOrder
    )
    from invoicing.services.invoice_helper import invoice_helper
    from lxml import etree
    from django.apps import apps
    import os
    
    print("="*80)
    print("TESTING INVOICE GENERATION")
    print("="*80)
    
    # Load template
    invoicing_app = apps.get_app_config('invoicing')
    xml_template_path = os.path.join(invoicing_app.path, 'inv_template', 'invoice.xml')
    parser = etree.XMLParser(remove_blank_text=False)
    base_document = etree.parse(xml_template_path, parser)
    
    # Create mock data
    mock_salon = MockSalon()
    mock_branch = MockBranch(mock_salon)
    mock_products = [
        MockProduct("Test Product", 1, 100.00, 100.00)
    ]
    mock_order = MockOrder(products=mock_products)
    
    # Generate invoice
    try:
        new_doc = invoice_helper.modify_xml(
            base_document=base_document,
            invoice_id="TEST-001",
            invoice_type_codename="0200000",
            invoice_type_code_value="388",
            icv=1,
            pih="NWZlY2ViNjZmZmM4NmYzOGQ5NTI3ODZjNmQ2OTZjNzljMmRiYzIzOWRkNGU5MWI0NjcyOWQ3M2EyN2ZiNTdlOQ==",
            instruction_note="Test",
            order=mock_order,
            branch=mock_branch
        )
        
        print("✅ Invoice XML generated successfully!")
        print("\nFirst 500 characters of generated XML:")
        print("-" * 80)
        xml_str = etree.tostring(new_doc, pretty_print=True, encoding='unicode')
        print(xml_str[:500])
        print("-" * 80)
        
        return new_doc
        
    except Exception as e:
        print(f"❌ Failed to generate invoice: {e}")
        import traceback
        traceback.print_exc()


def check_api_connectivity():
    """Test API connectivity to ZATCA"""
    import requests
    
    print("="*80)
    print("TESTING API CONNECTIVITY")
    print("="*80)
    
    urls = {
        "Simulation Compliance": "https://gw-fatoora.zatca.gov.sa/e-invoicing/simulation/compliance",
        "Production Compliance": "https://gw-fatoora.zatca.gov.sa/e-invoicing/core/compliance",
    }
    
    for name, url in urls.items():
        print(f"\n{name}: {url}")
        try:
            response = requests.post(
                url,
                headers={"Content-Type": "application/json"},
                json={},
                timeout=5
            )
            print(f"  Status: {response.status_code}")
            print(f"  Response: {response.text[:200]}...")
        except Exception as e:
            print(f"  ❌ Error: {e}")


# Quick commands
def debug():
    """Run all debug checks"""
    get_latest_error()
    print("\n")
    get_all_configs()


if __name__ == "__main__":
    print("\n" + "="*80)
    print("ZATCA ONBOARDING DEBUG HELPER")
    print("="*80)
    print("\nAvailable commands:")
    print("  python manage.py shell")
    print("  >>> from invoicing.debug_zatca import *")
    print("  >>> get_latest_error()        # Show latest error details")
    print("  >>> get_all_configs()         # List all configurations")
    print("  >>> test_invoice_generation() # Test invoice XML generation")
    print("  >>> check_api_connectivity()  # Test ZATCA API connection")
    print("  >>> debug()                   # Run all checks")
    print("="*80 + "\n")
