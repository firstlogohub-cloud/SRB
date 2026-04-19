import json
import time
import requests
from requests.auth import HTTPBasicAuth

class api_helper:
    
    @staticmethod
    def post_request_with_retries(url, headers, json_payload, auth=None, retries=3, backoff_factor=1,source=""):
        for attempt in range(retries):
            try:
                response = requests.post(url, headers=headers, data=json_payload, auth=auth)
                
                if response.status_code not in [200, 202]:
                    raise Exception(f"HTTP error: {response.status_code} - {response.text} - {source}")
                
                return response.text
            
            except requests.exceptions.ConnectionError as e:
                print(f"ConnectionError: {e}. Attempt {attempt + 1} of {retries}.")
                if attempt < retries - 1:
                    time.sleep(backoff_factor * (2 ** attempt))
                else:
                    raise

    @staticmethod
    def compliance_csid(cert_info, retries=3, backoff_factor=1):
        csr = cert_info['csr']
        OTP = cert_info['OTP']
        url = cert_info['complianceCsidUrl']

        json_payload = json.dumps({'csr': csr})
        
        headers = {
            'accept': 'application/json',
            'accept-language': 'en',
            'OTP': OTP,
            'Accept-Version': 'V2',
            'Content-Type': 'application/json',
        }

        return api_helper.post_request_with_retries(url, headers, json_payload, retries=retries, backoff_factor=backoff_factor)

    # ----------------------------------------------------------------------
    #  FIXED: production_csid() now reads from ZatcaConfig model
    # ----------------------------------------------------------------------
    @staticmethod
    def production_csid(config, retries=3, backoff_factor=1):
        request_id = config.compliance_request_id
        id_token = config.csid
        secret = config.secret
        # url = config.production_csid_url  # You must add this field or hardcode
        url = "https://gw-fatoora.zatca.gov.sa/e-invoicing/core/production/csids"

        json_payload = json.dumps({'compliance_request_id': request_id})

        headers = {
            'accept': 'application/json',
            'accept-language': 'en',
            # 'OTP': config.otp,
            'Accept-Version': 'V2',
            'Content-Type': 'application/json',
        }

        auth = HTTPBasicAuth(id_token, secret)
        return api_helper.post_request_with_retries(url, headers, json_payload, auth=auth, retries=retries, backoff_factor=backoff_factor,source="production csid")

    # ----------------------------------------------------------------------
    #  FIXED: compliance_checks() now reads from ZatcaConfig model
    # ----------------------------------------------------------------------
    @staticmethod
    def compliance_checks(config, json_payload, retries=3, backoff_factor=1):
        id_token = config.csid
        secret = config.secret
        url = config.compliance_checks_url  # You must add this field or hardcode

        headers = {
            'accept': 'application/json',
            'accept-language': 'en',
            'Accept-Version': 'V2',
            'Content-Type': 'application/json',
        }

        auth = HTTPBasicAuth(id_token, secret)
        return api_helper.post_request_with_retries(url, headers, json_payload, auth=auth, retries=retries, backoff_factor=backoff_factor)

    # ----------------------------------------------------------------------
    #  FIXED: invoice_reporting() now uses ZatcaConfig model
    # ----------------------------------------------------------------------
    @staticmethod
    def invoice_reporting(config, json_payload, retries=3, backoff_factor=1):
        """
        B2C simplified invoice reporting.
        Uses ZatcaConfig model instead of dict.
        """
        # testing
        # username = "TUlJRDNqQ0NBNFNnQXdJQkFnSVRFUUFBT0FQRjkwQWpzL3hjWHdBQkFBQTRBekFLQmdncWhrak9QUVFEQWpCaU1SVXdFd1lLQ1pJbWlaUHlMR1FCR1JZRmJHOWpZV3d4RXpBUkJnb0praWFKay9Jc1pBRVpGZ05uYjNZeEZ6QVZCZ29Ka2lhSmsvSXNaQUVaRmdkbGVIUm5ZWHAwTVJzd0dRWURWUVFERXhKUVVscEZTVTVXVDBsRFJWTkRRVFF0UTBFd0hoY05NalF3TVRFeE1Ea3hPVE13V2hjTk1qa3dNVEE1TURreE9UTXdXakIxTVFzd0NRWURWUVFHRXdKVFFURW1NQ1FHQTFVRUNoTWRUV0Y0YVcxMWJTQlRjR1ZsWkNCVVpXTm9JRk4xY0hCc2VTQk1WRVF4RmpBVUJnTlZCQXNURFZKcGVXRmthQ0JDY21GdVkyZ3hKakFrQmdOVkJBTVRIVlJUVkMwNE9EWTBNekV4TkRVdE16azVPVGs1T1RrNU9UQXdNREF6TUZZd0VBWUhLb1pJemowQ0FRWUZLNEVFQUFvRFFnQUVvV0NLYTBTYTlGSUVyVE92MHVBa0MxVklLWHhVOW5QcHgydmxmNHloTWVqeThjMDJYSmJsRHE3dFB5ZG84bXEwYWhPTW1Obzhnd25pN1h0MUtUOVVlS09DQWdjd2dnSURNSUd0QmdOVkhSRUVnYVV3Z2FLa2daOHdnWnd4T3pBNUJnTlZCQVFNTWpFdFZGTlVmREl0VkZOVWZETXRaV1F5TW1ZeFpEZ3RaVFpoTWkweE1URTRMVGxpTlRndFpEbGhPR1l4TVdVME5EVm1NUjh3SFFZS0NaSW1pWlB5TEdRQkFRd1BNems1T1RrNU9UazVPVEF3TURBek1RMHdDd1lEVlFRTURBUXhNVEF3TVJFd0R3WURWUVFhREFoU1VsSkVNamt5T1RFYU1CZ0dBMVVFRHd3UlUzVndjR3g1SUdGamRHbDJhWFJwWlhNd0hRWURWUjBPQkJZRUZFWCtZdm1tdG5Zb0RmOUJHYktvN29jVEtZSzFNQjhHQTFVZEl3UVlNQmFBRkp2S3FxTHRtcXdza0lGelZ2cFAyUHhUKzlObk1Ic0dDQ3NHQVFVRkJ3RUJCRzh3YlRCckJnZ3JCZ0VGQlFjd0FvWmZhSFIwY0RvdkwyRnBZVFF1ZW1GMFkyRXVaMjkyTG5OaEwwTmxjblJGYm5KdmJHd3ZVRkphUlVsdWRtOXBZMlZUUTBFMExtVjRkR2RoZW5RdVoyOTJMbXh2WTJGc1gxQlNXa1ZKVGxaUFNVTkZVME5CTkMxRFFTZ3hLUzVqY25Rd0RnWURWUjBQQVFIL0JBUURBZ2VBTUR3R0NTc0dBUVFCZ2pjVkJ3UXZNQzBHSlNzR0FRUUJnamNWQ0lHR3FCMkUwUHNTaHUyZEpJZk8reG5Ud0ZWbWgvcWxaWVhaaEQ0Q0FXUUNBUkl3SFFZRFZSMGxCQll3RkFZSUt3WUJCUVVIQXdNR0NDc0dBUVVGQndNQ01DY0dDU3NHQVFRQmdqY1ZDZ1FhTUJnd0NnWUlLd1lCQlFVSEF3TXdDZ1lJS3dZQkJRVUhBd0l3Q2dZSUtvWkl6ajBFQXdJRFNBQXdSUUloQUxFL2ljaG1uV1hDVUtVYmNhM3ljaThvcXdhTHZGZEhWalFydmVJOXVxQWJBaUE5aEM0TThqZ01CQURQU3ptZDJ1aVBKQTZnS1IzTEUwM1U3NWVxYkMvclhBPT0="
        # password = "CkYsEXfV8c1gFHAtFWoZv73pGMvh/Qyo4LzKM2h/8Hg="

        # can be simulation or production
        username = config.production_csid          # binarySecurityToken
        password = config.production_secret          # secret returned by ZATCA

        url = getattr(
            config,
            "reporting_url",
            # "https://gw-fatoora.zatca.gov.sa/e-invoicing/developer-portal/invoices/reporting/single"
            # "https://gw-fatoora.zatca.gov.sa/e-invoicing/simulation/invoices/reporting/single"
            "https://gw-fatoora.zatca.gov.sa/e-invoicing/core/invoices/reporting/single"
        )

        headers = {
            'accept': 'application/json',
            'accept-language': 'en',
            'Clearance-Status': "0",
            'Accept-Version': 'V2',
            'Content-Type': 'application/json',
        }
        print("USERNAME:", username[:20], "...")
        print("PASSWORD:", password[:10], "...")
        print("URL:", url)

        auth = HTTPBasicAuth(username, password)
        return api_helper.post_request_with_retries(url, headers, json_payload, auth=auth, retries=retries, backoff_factor=backoff_factor)

    # ----------------------------------------------------------------------
    #  FIXED: invoice_clearance() now uses ZatcaConfig model
    # ----------------------------------------------------------------------
    @staticmethod
    def invoice_clearance(config, json_payload, retries=3, backoff_factor=1):
        """
        Standard invoice clearance (not used in B2C).
        """

        id_token = config.csid
        secret = config.secret

        url = getattr(
            config,
            "clearance_url",
            "https://gw-fatoora.zatca.gov.sa/e-invoicing/sandbox/clearance/standard-invoices"
        )

        headers = {
            'accept': 'application/json',
            'accept-language': 'en',
            'Clearance-Status': '1',
            'Accept-Version': 'V2',
            'Content-Type': 'application/json',
        }

        auth = HTTPBasicAuth(id_token, secret)
        return api_helper.post_request_with_retries(url, headers, json_payload, auth=auth, retries=retries, backoff_factor=backoff_factor)

    # ----------------------------------------------------------------------
    #  NO CHANGE BELOW
    # ----------------------------------------------------------------------
    @staticmethod
    def load_json_from_file(file_path):
        try:
            with open(file_path, 'r') as file:
                return json.load(file)
        except FileNotFoundError:
            raise Exception(f"File not found: {file_path}")
        except json.JSONDecodeError as e:
            raise Exception(f"Error parsing JSON: {str(e)}")

    @staticmethod
    def save_json_to_file(file_path, data):
        try:
            with open(file_path, 'w') as file:
                json.dump(data, file, indent=4, ensure_ascii=False, separators=(',', ': '))
        except Exception as e:
            raise Exception(f"Error saving JSON: {str(e)}")

    @staticmethod
    def clean_up_json(api_response, request_type, api_url):
        array_response = json.loads(api_response)
        array_response['requestType'] = request_type
        array_response['apiUrl'] = api_url

        array_response = {k: v for k, v in array_response.items() if v is not None}

        reordered_response = {
            'requestType': array_response.pop('requestType'),
            'apiUrl': array_response.pop('apiUrl'),
            **array_response
        }

        return json.dumps(reordered_response, indent=4, ensure_ascii=False, separators=(',', ': '))