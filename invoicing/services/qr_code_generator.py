import base64
import os
import re
import tempfile
import xml.etree.ElementTree as ET
from OpenSSL import crypto
try:
    # Prefer cryptography to reliably extract certificate fields
    from cryptography import x509 as crypto_x509
    from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature
    from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
except Exception:
    crypto_x509 = None
try:
    from asn1crypto import x509 as asn1_x509
except Exception:
    asn1_x509 = None

class qr_code_generator:

    @staticmethod
    def generate_qr_code(canonical_xml, invoice_hash, signature_value, ecdsa_result, debug: bool = False):
        invoice_details = qr_code_generator.get_invoice_details(canonical_xml) #, invoice_hash, signature_value)

        # Retrieve the InvoiceTypeCode name (from position 8 in array)
        #invoice_type_code_name = invoice_details[8]
        invoice_details.append(invoice_hash)
        invoice_details.append(signature_value)
        #result = qr_code_generator.get_public_key_and_signature(x509_certificate_content)
        invoice_details.append(ecdsa_result['public_key'])
        # Decide signature format for QR payload
        # Default to DER (ASN.1) for compliance servers; set ZATCA_QR_SIGNATURE_FORMAT='RAW' to use r||s
        sig_format = os.environ.get('ZATCA_QR_SIGNATURE_FORMAT', 'DER').upper()
        if sig_format == 'RAW' and ecdsa_result.get('signature_raw') is not None:
            sig_for_qr = ecdsa_result['signature_raw']
            sig_choice = 'RAW'
        else:
            # Fall back to DER signature (authoritative from certificate)
            sig_for_qr = ecdsa_result.get('signature')
            sig_choice = 'DER'

        invoice_details.append(sig_for_qr)

        # Debug prints
        print(ecdsa_result['public_key'].hex())
        if 'signature_raw' in ecdsa_result:
            print('signature_raw (r||s):', ecdsa_result['signature_raw'].hex())
        if 'signature' in ecdsa_result:
            print('signature (DER):', ecdsa_result['signature'].hex())
        print(f"[debug] signature chosen for QR: {sig_choice} (len={len(sig_for_qr) if sig_for_qr is not None else 'None'})")

        base64_qr_code = qr_code_generator.generate_qr_code_from_values(invoice_details, debug=debug)

        return base64_qr_code

    @staticmethod
    def get_invoice_details(xml): #, invoice_hash, signature_value)
        xml_object = ET.fromstring(xml)

        #invoice_type_code = xml_object.find('.//{urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2}InvoiceTypeCode').text
        invoice_type_code_name = xml_object.find('.//{urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2}InvoiceTypeCode').get('name')

        supplier_name = xml_object.find('.//{urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2}AccountingSupplierParty/{urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2}Party/{urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2}PartyLegalEntity/{urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2}RegistrationName').text
        company_id = xml_object.find('.//{urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2}AccountingSupplierParty/{urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2}Party/{urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2}PartyTaxScheme/{urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2}CompanyID').text
        issue_date_time = xml_object.find('.//{urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2}IssueDate').text + 'T' + xml_object.find('.//{urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2}IssueTime').text
        payable_amount = xml_object.find('.//{urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2}LegalMonetaryTotal/{urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2}PayableAmount').text
        tax_amount = xml_object.find('.//{urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2}TaxTotal/{urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2}TaxAmount').text

        return [
            None,  # Index 0 is unused
            supplier_name,
            company_id,
            issue_date_time,
            payable_amount,
            tax_amount
            #invoice_hash,
            #signature_value,
            #invoice_type_code_name
        ]

    @staticmethod
    def generate_qr_code_from_values(invoice_details, debug: bool = False):
        data = b''
        tlv_components = []
        for key, value in enumerate(invoice_details[1:], start=1):
            # Normalize scalar types
            if value is None:
                if debug:
                    print(f"[debug] skipping tag {key}: None")
                continue
            if isinstance(value, str):
                value = value.encode('utf-8')
            elif isinstance(value, int):
                value = str(value).encode('utf-8')
            elif not isinstance(value, (bytes, bytearray)):
                # Try to stringify as a last resort
                value = str(value).encode('utf-8')

            tlv_data = qr_code_generator.write_tlv(key, value, debug=debug)
            if debug:
                print(f"[debug] tag={key} len={len(value)} prefix={value.hex()[:60]}")
            data += tlv_data
            tlv_components.append((key, value))

        # Ensure to check if data is empty
        if not data:
            print("No data generated for QR code!")

        # Validate TLV by parsing it back
        try:
            parsed = []
            i = 0
            while i < len(data):
                tag = data[i]
                length = data[i+1]
                val = data[i+2:i+2+length]
                parsed.append((tag, val))
                i += 2 + length

            if len(parsed) != len(tlv_components):
                raise ValueError('Parsed TLV count does not match components')

            for (exp_tag, exp_val), (got_tag, got_val) in zip(tlv_components, parsed):
                if exp_tag != got_tag or exp_val != got_val:
                    raise ValueError(f"TLV mismatch for tag {exp_tag}: expected {exp_val[:20].hex()} got {got_val[:20].hex()}")

        except Exception as e:
            print('[error] TLV validation failed:', e)
            if debug:
                print('[debug] raw tlv hex:', data.hex()[:400])
                for idx, (t, v) in enumerate(tlv_components):
                    print(f'[debug] expected {idx}: tag={t} len={len(v)} prefix={v.hex()[:80]}')
            raise

        return base64.b64encode(data).decode()

    @staticmethod
    def write_tlv(tag: int, value: bytes, debug: bool = False) -> bytes:
        """
        Build a simple TLV for a single-byte tag and single-byte length.
        Format: <tag:1 byte><length:1 byte><value:bytes>

        - Skips None values by returning empty bytes.
        - Raises on invalid types or if the value is too large for a single length byte.
        """
        if value is None:
            return b''
        if not isinstance(value, (bytes, bytearray)):
            raise TypeError('value must be bytes')
        if tag < 0 or tag > 0xFF:
            raise ValueError('tag must fit in one byte')
        length = len(value)
        if length > 0xFF:
            raise ValueError('value too long for single-byte TLV length')
        tlv = bytes([tag]) + bytes([length]) + bytes(value)
        if debug:
            print(f"[debug] write_tlv tag={tag} len={length} hex={tlv.hex()[:200]}")
        return tlv

    @staticmethod
    def get_public_key_and_signature(certificate_base64, debug: bool = False):
        temp_file_path = None
        try:
            # Normalize input: PEM string, base64(DER), or base64(base64(DER))
            der_data = None
            pem_text = None

            if isinstance(certificate_base64, str) and certificate_base64.strip().startswith('-----BEGIN'):
                pem_text = certificate_base64.strip()
            else:
                # First decode
                try:
                    decoded1 = base64.b64decode(certificate_base64)
                except Exception:
                    raise Exception('Provided certificate is not valid base64 or PEM')

                # If decoded1 looks like PEM, use it
                if decoded1.strip().startswith(b'-----BEGIN'):
                    pem_text = decoded1.decode()
                # If decoded1 looks like raw DER (starts with ASN.1 SEQUENCE)
                elif len(decoded1) > 0 and decoded1[0] == 0x30:
                    der_data = decoded1
                else:
                    # Maybe it's double-base64 encoded: decode again
                    try:
                        decoded2 = base64.b64decode(decoded1)
                        if len(decoded2) > 0 and decoded2[0] == 0x30:
                            der_data = decoded2
                        elif decoded2.strip().startswith(b'-----BEGIN'):
                            pem_text = decoded2.decode()
                        else:
                            # Fallback: treat decoded1 as DER candidate
                            der_data = decoded1
                    except Exception:
                        der_data = decoded1

            # Use cryptography for deterministic certificate parsing
            if crypto_x509 is None:
                raise Exception('cryptography package is required for deterministic certificate parsing')

            if der_data is not None:
                cert_obj = crypto_x509.load_der_x509_certificate(der_data)
                used_der = der_data
            elif pem_text is not None:
                m = re.search(r'-----BEGIN CERTIFICATE-----(.+)-----END CERTIFICATE-----', pem_text, re.DOTALL)
                if not m:
                    raise Exception('Could not parse PEM certificate')
                der_blob = base64.b64decode(m.group(1).replace('\n', ''))
                cert_obj = crypto_x509.load_der_x509_certificate(der_blob)
                used_der = der_blob
            else:
                raise Exception('Could not determine certificate format')

            public_key_der = cert_obj.public_key().public_bytes(Encoding.DER, PublicFormat.SubjectPublicKeyInfo)

            # Extract DER signature
            signature = cert_obj.signature
            signature_raw = None

            if debug:
                try:
                    print(f"[debug] input_type={'DER' if der_data is not None else 'PEM'}, der_len={len(used_der)}")
                    print(f"[debug] cert.signature (DER hex prefix): {signature.hex()[:80]}")
                except Exception:
                    pass

            # Convert DER ECDSA signature to raw r||s (coordinate length from public key)
            try:
                r, s = decode_dss_signature(signature)
                pub_numbers = cert_obj.public_key().public_numbers()
                coord_len = max((pub_numbers.x.bit_length() + 7) // 8, (pub_numbers.y.bit_length() + 7) // 8)
                if coord_len == 0:
                    coord_len = 32
                r_bytes = int(r).to_bytes(coord_len, byteorder='big')
                s_bytes = int(s).to_bytes(coord_len, byteorder='big')
                signature_raw = r_bytes + s_bytes
            except Exception:
                signature_raw = None

            # ASN.1 cross-check (if available) to detect parsing mismatches
            if asn1_x509 is not None:
                try:
                    asn1_cert = asn1_x509.Certificate.load(used_der)
                    asn1_sig = asn1_cert['signature_value'].native
                    # asn1_sig may include the unused bits byte or be the inner DER; normalize
                    if isinstance(asn1_sig, bytes):
                        if len(asn1_sig) > 0 and asn1_sig[0] == 0x00 and len(asn1_sig) > 1 and asn1_sig[1] == 0x30:
                            asn1_inner = asn1_sig[1:]
                        else:
                            asn1_inner = asn1_sig
                    else:
                        asn1_inner = bytes(asn1_sig)

                    if debug:
                        print(f"[debug] asn1 signature hex prefix: {asn1_inner.hex()[:80]}")

                    if asn1_inner != signature:
                        # Log mismatch; keep cryptography's signature as authoritative
                        print('[warning] signature mismatch between cryptography and asn1crypto')
                        if debug:
                            print('[debug] cryptography sig:', signature.hex())
                            print('[debug] asn1 sig:', asn1_inner.hex())
                except Exception:
                    if debug:
                        print('[debug] asn1crypto failed to parse certificate for cross-check')

            result = {
                'public_key': public_key_der,
                'signature': signature
            }

            if signature_raw is not None:
                result['signature_raw'] = signature_raw

            return result
        except Exception as e:
            raise Exception("[Error] Failed to process certificate: " + str(e))
        finally:
            if temp_file_path:
                try:
                    if os.path.exists(temp_file_path):
                        os.unlink(temp_file_path)
                except Exception:
                    pass