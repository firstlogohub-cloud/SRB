import base64
import re
from cryptography import x509
from cryptography.x509.oid import NameOID, ObjectIdentifier
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.backends import default_backend

#ooold
class Csr_Generator:
    """
    This class is a cleaned, Django‑friendly version of the official ZATCA sample CSR generator.
    It matches the sample *exactly* in:
      - Key type (SECP256K1)
      - Subject fields
      - SAN OIDs
      - Microsoft extension OID
      - ASN.1 encoding behavior
      - PEM → base64 behavior
      - Private key stripping behavior
    """

    def __init__(self, config, environment_type):
        self.config = config
        self.environment_type = environment_type
        self.asn_template = self._get_asn_template()

    def _get_asn_template(self):
        if self.environment_type == "NonProduction":
            return "TSTZATCA-Code-Signing"
        elif self.environment_type == "Simulation":
            return "PREZATCA-Code-Signing"
        elif self.environment_type == "Production":
            return "ZATCA-Code-Signing"
        else:
            raise ValueError("Invalid environment type")

    # ---------------------------------------------------------
    # 1) Generate SECP256K1 private key
    # ---------------------------------------------------------
    def _generate_private_key(self):
        return ec.generate_private_key(ec.SECP256K1(), default_backend())

    # ---------------------------------------------------------
    # 2) Generate CSR 
    # ---------------------------------------------------------
    def _der_printable_string(self,value: str) -> bytes:
        encoded = value.encode("ascii")
        return bytes([0x13, len(encoded)]) + encoded
    
    def generate_csr(self):
        private_key = self._generate_private_key()

        # -----------------------------
        # SUBJECT
        # -----------------------------
        subject = x509.Name([
            x509.NameAttribute(NameOID.COUNTRY_NAME, self.config.get("csr.country.name", "SA")),
            x509.NameAttribute(NameOID.ORGANIZATIONAL_UNIT_NAME, self.config.get("csr.organization.unit.name", "")),
            x509.NameAttribute(NameOID.ORGANIZATION_NAME, self.config.get("csr.organization.name", "")),
            x509.NameAttribute(NameOID.COMMON_NAME, self.config.get("csr.common.name", "")),
        ])

        csr_builder = x509.CertificateSigningRequestBuilder().subject_name(subject)

        # -----------------------------------------------------
        # MICROSOFT OID EXTENSION
        # OID: 1.3.6.1.4.1.311.20.2
        # -----------------------------------------------------
        # csr_builder = csr_builder.add_extension(
        #     x509.UnrecognizedExtension(
        #         ObjectIdentifier("1.3.6.1.4.1.311.20.2"),
        #         self.asn_template.encode()
        #     ),
        #     critical=False
        # )

        csr_builder = csr_builder.add_extension(
            x509.UnrecognizedExtension(
                ObjectIdentifier("1.3.6.1.4.1.311.20.2"),
                self._der_printable_string(self.asn_template)
            ),
            critical=False
        )

        # -----------------------------------------------------
        # SAN (directoryName) — OIDs
        # -----------------------------------------------------
        san_dir = x509.Name([
            x509.NameAttribute(ObjectIdentifier("2.5.4.4"), self.config.get("csr.serial.number", "")),
            x509.NameAttribute(ObjectIdentifier("0.9.2342.19200300.100.1.1"), self.config.get("csr.organization.identifier", "")),
            x509.NameAttribute(ObjectIdentifier("2.5.4.12"), self.config.get("csr.invoice.type", "")),
            x509.NameAttribute(ObjectIdentifier("2.5.4.26"), self.config.get("csr.location.address", "")),
            x509.NameAttribute(ObjectIdentifier("2.5.4.15"), self.config.get("csr.industry.business.category", "")),
        ])

        csr_builder = csr_builder.add_extension(
            x509.SubjectAlternativeName([x509.DirectoryName(san_dir)]),
            critical=False
        )

        # -----------------------------------------------------
        # SIGN CSR (SHA256)
        # -----------------------------------------------------
        csr = csr_builder.sign(private_key, hashes.SHA256(), default_backend())

        # -----------------------------------------------------
        # PRIVATE KEY (strip header/footer, remove newlines)
        # -----------------------------------------------------
        private_key_pem = private_key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.TraditionalOpenSSL,
            serialization.NoEncryption()
        )

        private_key_content = re.sub(
            r"-----BEGIN .* PRIVATE KEY-----|-----END .* PRIVATE KEY-----|\n",
            "",
            private_key_pem.decode("utf-8")
        )

        # -----------------------------------------------------
        # CSR → PEM → base64
        # -----------------------------------------------------
        csr_pem = csr.public_bytes(serialization.Encoding.PEM)
        csr_base64 = base64.b64encode(csr_pem).decode("utf-8")

        return private_key_content, csr_base64