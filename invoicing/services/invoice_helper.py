import base64
from lxml import etree 
import uuid
from datetime import date
from decimal import Decimal
from datetime import datetime

class invoice_helper:

    @staticmethod
    def is_simplified_invoice(xml):
        namespace = {'cbc': 'urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2'}
        invoice_type_code_node = xml.find('.//cbc:InvoiceTypeCode', namespaces=namespace)
        if invoice_type_code_node is not None:
            name_attribute = invoice_type_code_node.get('name')
            return name_attribute.startswith('02')
        return False

    @staticmethod
    def modify_xml(base_document, invoice_id, invoice_type_codename, invoice_type_code_value,
                icv, pih, instruction_note, order, branch):

        # Clone original XML
        new_doc = etree.ElementTree(
            etree.fromstring(
                etree.tostring(base_document.getroot(), pretty_print=True)
            )
        )

        ns = {
            'cbc': 'urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2',
            'cac': 'urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2'
        }

        root = new_doc.getroot()

        # -----------------------------
        # 1. Basic Invoice Metadata
        # -----------------------------
        new_doc.find('.//cbc:ID', ns).text = invoice_id
        new_doc.find('.//cbc:UUID', ns).text = str(uuid.uuid4()).upper()

        inv_type = new_doc.find('.//cbc:InvoiceTypeCode', ns)
        inv_type.text = invoice_type_code_value
        inv_type.set("name", invoice_type_codename)
        # ---------------------------------------------------------
        # ⭐ NEW: Insert correct <cbc:Note> for Credit/Debit Notes
        # ---------------------------------------------------------
        if invoice_type_code_value in ["381", "383"]:
            payment_means = new_doc.find('.//cac:PaymentMeans', ns)
            if payment_means is not None:
                old_note = payment_means.find('cbc:InstructionNote', ns)
                if old_note is not None:
                    payment_means.remove(old_note)
                instr = etree.SubElement( payment_means, '{urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2}InstructionNote' )
                instr.text = instruction_note or "Reason not provided"
        # ---------------------------------------------------------

        today = date.today().strftime("%Y-%m-%d")
        new_doc.find('.//cbc:IssueDate', ns).text = today
        delivery_node = new_doc.find('.//cac:Delivery/cbc:ActualDeliveryDate', ns)
        if delivery_node is not None:
            delivery_node.text = today

    

        current_time = datetime.now().strftime("%H:%M:%S")
        issue_time_node = new_doc.find('.//cbc:IssueTime', ns)
        if issue_time_node is not None:
            issue_time_node.text = current_time


        # -----------------------------
        # 2. ICV + PIH
        # -----------------------------
        icv_node = new_doc.find(".//cac:AdditionalDocumentReference[cbc:ID='ICV']/cbc:UUID", ns)
        if icv_node is not None:
            icv_node.text = str(icv)

        pih_node = new_doc.find(".//cac:AdditionalDocumentReference[cbc:ID='PIH']/cac:Attachment/cbc:EmbeddedDocumentBinaryObject", ns)
        if pih_node is not None:
            pih_node.text = pih

        # -----------------------------
        # 3. Supplier Information
        # -----------------------------
        def set_or_default(path, value, default):
            node = new_doc.find(path, ns)
            if node is not None:
             node.text = str(value if value not in (None, "", 0) else default)
             
        salon = branch.salon if hasattr(branch, "salon") else None

        set_or_default('.//cac:AccountingSupplierParty//cbc:RegistrationName',
                    getattr(salon, "name", None),
                    "Salon")
        # set_or_default('.//cac:AccountingSupplierParty//cbc:RegistrationName',
        #             "مؤسسة هشام سليمان السليمان للتجارة",
        #             "Salon")

        set_or_default('.//cac:AccountingSupplierParty//cbc:CompanyID',
                    getattr(salon, "tax_number", None),
                    "300000000000003")

        set_or_default('.//cac:AccountingSupplierParty//cbc:ID[@schemeID="CRN"]',
                    getattr(salon, "cr_number", None),
                    "1010000000")

        set_or_default('.//cac:AccountingSupplierParty//cbc:StreetName',
                    getattr(branch, "street_name", None),
                    "Unknown Street")

        set_or_default('.//cac:AccountingSupplierParty//cbc:BuildingNumber',
                    getattr(branch, "building_number", None),
                    "0000")

        set_or_default('.//cac:AccountingSupplierParty//cbc:CityName',
                    getattr(branch, "city_name", None),
                    "Riyadh")

        set_or_default('.//cac:AccountingSupplierParty//cbc:PostalZone',
                    getattr(branch, "postal_code", None),
                    "00000")

        # Optional: CitySubdivisionName
        city_sub_node = new_doc.find('.//cac:AccountingSupplierParty//cbc:CitySubdivisionName', ns)
        if city_sub_node is not None:
            if branch.city_subdivision:
                city_sub_node.text = branch.city_subdivision
            else:
                parent = city_sub_node.getparent()
                parent.remove(city_sub_node)

        # Country code
        set_or_default('.//cac:AccountingSupplierParty//cac:Country//cbc:IdentificationCode',
                    getattr(branch, "country_code", None),
                    "SA")
        # -----------------------------
        # 4. Customer Information (B2C: no buyer VAT)
        # -----------------------------
        # Remove buyer VAT
        cust_vat = new_doc.find('.//cac:AccountingCustomerParty//cbc:CompanyID', ns)
        if cust_vat is not None:
            cust_vat.getparent().remove(cust_vat)

        # Remove customer PartyTaxScheme
        cust_tax_scheme = new_doc.find('.//cac:AccountingCustomerParty//cac:PartyTaxScheme', ns)
        if cust_tax_scheme is not None:
            cust_tax_scheme.getparent().remove(cust_tax_scheme)

        # Remove customer PartyLegalEntity if static
        cust_legal = new_doc.find('.//cac:AccountingCustomerParty//cac:PartyLegalEntity', ns)
        if cust_legal is not None:
            cust_legal.getparent().remove(cust_legal)

        # Remove customer PostalAddress if static
        cust_address = new_doc.find('.//cac:AccountingCustomerParty//cac:PostalAddress', ns)
        if cust_address is not None:
            cust_address.getparent().remove(cust_address)


        # -----------------------------
        # 5. Remove Static Invoice Lines
        # -----------------------------
        parent = new_doc.find('.//cac:InvoiceLine/..', ns)
        if parent is None:
            parent = root

        for line in new_doc.findall('.//cac:InvoiceLine', ns):
            parent.remove(line)

        # -----------------------------
        # 6. Add Dynamic Invoice Lines (Products + Services) and accumulate totals
        # -----------------------------
        line_id = 1
        doc_net_total = Decimal("0.00")
        doc_vat_total = Decimal("0.00")

        def add_line(name, quantity, price_after_discount, vat_amount, unit_price):
            nonlocal line_id, doc_net_total, doc_vat_total

            line = etree.Element('{urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2}InvoiceLine')

            # ID
            id_el = etree.SubElement(line, '{urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2}ID')
            id_el.text = str(line_id)

            # Quantity
            qty_el = etree.SubElement(line, '{urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2}InvoicedQuantity')
            qty_el.set("unitCode", "PCE")
            qty_el.text = f"{quantity}"

            # LineExtensionAmount (net)
            ext_el = etree.SubElement(line, '{urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2}LineExtensionAmount')
            ext_el.set("currencyID", "SAR")
            ext_el.text = f"{price_after_discount:.2f}"

            # TaxTotal (line VAT)
            tax_total = etree.SubElement(line, '{urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2}TaxTotal')
            tax_amount_el = etree.SubElement(tax_total, '{urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2}TaxAmount')
            tax_amount_el.set("currencyID", "SAR")
            tax_amount_el.text = f"{vat_amount:.2f}"

            # Item
            item_el = etree.SubElement(line, '{urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2}Item')
            name_el = etree.SubElement(item_el, '{urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2}Name')
            name_el.text = name

            # ClassifiedTaxCategory (VAT category S 15%)
            tax_cat = etree.SubElement(item_el, '{urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2}ClassifiedTaxCategory')
            tax_cat_id = etree.SubElement(tax_cat, '{urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2}ID')
            tax_cat_id.text = "S"
            tax_cat_percent = etree.SubElement(tax_cat, '{urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2}Percent')
            tax_cat_percent.text = "15.00"
            tax_scheme = etree.SubElement(tax_cat, '{urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2}TaxScheme')
            tax_scheme_id = etree.SubElement(tax_scheme, '{urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2}ID')
            tax_scheme_id.text = "VAT"

            # Price
            price_el = etree.SubElement(line, '{urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2}Price')
            price_amount = etree.SubElement(price_el, '{urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2}PriceAmount')
            price_amount.set("currencyID", "SAR")
            price_amount.text = f"{unit_price:.2f}"

            parent.append(line)
            line_id += 1

            # Accumulate totals
            doc_net_total += price_after_discount
            doc_vat_total += vat_amount

        # Products
        for p in order.orderproduct_set.all():
            line_net = p.price_after_discount * p.quantity
            line_vat = (line_net * Decimal("0.15"))
            add_line(
                name=p.product_name,
                quantity=p.quantity,
                price_after_discount=line_net,
                vat_amount=line_vat,
                unit_price=p.sale_price,
            )

        # Services
        for s in order.orderservice_set.all():
            line_net = s.price_after_discount * s.quantity
            line_vat = (line_net * Decimal("0.15"))
            add_line(
                name=s.service_name,
                quantity=s.quantity,
                price_after_discount=line_net,
                vat_amount=line_vat,
                unit_price=s.sale_price,
            )

        # -----------------------------
        # 7. Header Totals derived from lines (ZATCA consistency)
        # -----------------------------
        doc_net_total = doc_net_total.quantize(Decimal("0.01"))
        doc_vat_total = doc_vat_total.quantize(Decimal("0.01"))
        doc_gross_total = (doc_net_total + doc_vat_total).quantize(Decimal("0.01"))

        # LegalMonetaryTotal
        totals_mapping = {
            './/cac:LegalMonetaryTotal/cbc:LineExtensionAmount': doc_net_total,
            './/cac:LegalMonetaryTotal/cbc:TaxExclusiveAmount': doc_net_total,
            './/cac:LegalMonetaryTotal/cbc:TaxInclusiveAmount': doc_gross_total,
            './/cac:LegalMonetaryTotal/cbc:PayableAmount': doc_gross_total,
        }

        for path, value in totals_mapping.items():
            node = new_doc.find(path, ns)
            if node is not None:
                node.text = f"{value:.2f}"

        # Header TaxTotal + TaxSubtotal (VAT breakdown)
        # First TaxTotal
        header_tax_total = new_doc.find('.//cac:TaxTotal', ns)
        if header_tax_total is not None:
            tax_amount_node = header_tax_total.find('cbc:TaxAmount', ns)
            if tax_amount_node is not None:
                tax_amount_node.text = f"{doc_vat_total:.2f}"

        # TaxTotal with TaxSubtotal (if present in template)
        header_tax_total_with_sub = new_doc.findall('.//cac:TaxTotal', ns)
        if len(header_tax_total_with_sub) > 1:
            header_tax_total_with_sub = header_tax_total_with_sub[1]
        else:
            header_tax_total_with_sub = header_tax_total

        if header_tax_total_with_sub is not None:
            # TaxAmount at this level
            tax_amount_node2 = header_tax_total_with_sub.find('cbc:TaxAmount', ns)
            if tax_amount_node2 is not None:
                tax_amount_node2.text = f"{doc_vat_total:.2f}"

            # TaxSubtotal
            tax_subtotal = header_tax_total_with_sub.find('cac:TaxSubtotal', ns)
            if tax_subtotal is None:
                tax_subtotal = etree.SubElement(header_tax_total_with_sub, '{urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2}TaxSubtotal')

            taxable_amount_node = tax_subtotal.find('cbc:TaxableAmount', ns)
            if taxable_amount_node is None:
                taxable_amount_node = etree.SubElement(tax_subtotal, '{urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2}TaxableAmount')
                taxable_amount_node.set("currencyID", "SAR")
            taxable_amount_node.text = f"{doc_net_total:.2f}"

            tax_amount_sub_node = tax_subtotal.find('cbc:TaxAmount', ns)
            if tax_amount_sub_node is None:
                tax_amount_sub_node = etree.SubElement(tax_subtotal, '{urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2}TaxAmount')
                tax_amount_sub_node.set("currencyID", "SAR")
            tax_amount_sub_node.text = f"{doc_vat_total:.2f}"

            # TaxCategory under TaxSubtotal
            tax_cat = tax_subtotal.find('cac:TaxCategory', ns)
            if tax_cat is None:
                tax_cat = etree.SubElement(tax_subtotal, '{urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2}TaxCategory')

            tax_cat_id = tax_cat.find('cbc:ID', ns)
            if tax_cat_id is None:
                tax_cat_id = etree.SubElement(tax_cat, '{urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2}ID')
                tax_cat_id.set("schemeID", "UN/ECE 5305")
                tax_cat_id.set("schemeAgencyID", "6")
            tax_cat_id.text = "S"

            tax_cat_percent = tax_cat.find('cbc:Percent', ns)
            if tax_cat_percent is None:
                tax_cat_percent = etree.SubElement(tax_cat, '{urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2}Percent')
            tax_cat_percent.text = "15.00"

            tax_scheme = tax_cat.find('cac:TaxScheme', ns)
            if tax_scheme is None:
                tax_scheme = etree.SubElement(tax_cat, '{urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2}TaxScheme')

            tax_scheme_id = tax_scheme.find('cbc:ID', ns)
            if tax_scheme_id is None:
                tax_scheme_id = etree.SubElement(tax_scheme, '{urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2}ID')
                tax_scheme_id.set("schemeID", "UN/ECE 5153")
                tax_scheme_id.set("schemeAgencyID", "6")
            tax_scheme_id.text = "VAT"


        print("\n===== GENERATED XML =====\n")
        print(etree.tostring(new_doc, pretty_print=True, encoding="unicode"))
        print("\n=========================\n")
        return new_doc





    
    @staticmethod
    def extract_invoice_hash_and_base64_qr_code(xml_input):
        if isinstance(xml_input, str):
            decoded_xml = base64.b64decode(xml_input)
            if decoded_xml is None:
                raise ValueError("Invalid Base64 string provided.")
            xml_input = decoded_xml
        elif not isinstance(xml_input, (bytes, etree._Element)):
            raise ValueError("Input must be a string or lxml.etree._Element.")

        # Load XML into an lxml Element
        if isinstance(xml_input, bytes):
            doc = etree.fromstring(xml_input)
        else:
            doc = xml_input  # Assume it's already an lxml Element

        # Initialize XPath with namespaces
        namespaces = {
            'ext': "urn:oasis:names:specification:ubl:schema:xsd:CommonExtensionComponents-2",
            'ds': "http://www.w3.org/2000/09/xmldsig#",
            'cbc': "urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2",
            'cac': "urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2"
        }

        # Extract invoiceHash
        invoice_hash_node = doc.xpath("//ds:Reference[@Id='invoiceSignedData']/ds:DigestValue", namespaces=namespaces)
        invoice_hash = invoice_hash_node[0].text if invoice_hash_node else None

        # Extract base64QRCode
        base64_qr_code_node = doc.xpath("//cac:AdditionalDocumentReference[cbc:ID='QR']/cac:Attachment/cbc:EmbeddedDocumentBinaryObject", namespaces=namespaces)
        base64_qr_code = base64_qr_code_node[0].text if base64_qr_code_node else None

        return invoice_hash, base64_qr_code
    