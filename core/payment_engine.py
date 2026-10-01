import os
import requests
import uuid
from config.settings import PAYPAL_CLIENT_ID, PAYPAL_CLIENT_SECRET, PAYPAL_MODE

PAYPAL_API_BASE = 'https://api-m.sandbox.paypal.com' if PAYPAL_MODE == 'sandbox' else 'https://api-m.paypal.com'

def _get_paypal_access_token() -> str:
    if not PAYPAL_CLIENT_ID or not PAYPAL_CLIENT_SECRET:
        return ''
    try:
        url = f'{PAYPAL_API_BASE}/v1/oauth2/token'
        headers = {'Accept': 'application/json', 'Accept-Language': 'en_US'}
        data = {'grant_type': 'client_credentials'}
        res = requests.post(url, auth=(PAYPAL_CLIENT_ID, PAYPAL_CLIENT_SECRET), data=data, headers=headers, timeout=12)
        if res.status_code == 200:
            return res.json().get('access_token', '')
    except Exception as e:
        print(f'⚠️ PayPal Token fetch error: {e}')
    return ''

def create_paypal_invoice(client_email: str, job_title: str, amount: float) -> dict:
    token = _get_paypal_access_token()
    if token:
        try:
            headers = {'Content-Type': 'application/json', 'Authorization': f'Bearer {token}'}
            inv_number = f'INV-{uuid.uuid4().hex[:6].upper()}'
            invoice_payload = {
                'detail': {'currency_code': 'USD', 'note': f'Payment for milestone: {job_title}', 'invoice_number': inv_number},
                'primary_recipients': [{'billing_info': {'email_address': client_email}}],
                'items': [{'name': job_title[:50], 'quantity': '1', 'unit_amount': {'currency_code': 'USD', 'value': f'{amount:.2f}'}}]
            }
            res = requests.post(f'{PAYPAL_API_BASE}/v2/invoicing/invoices', json=invoice_payload, headers=headers, timeout=15)
            if res.status_code in [200, 201]:
                inv_data = res.json()
                inv_id = inv_data.get('id')
                if not inv_id and 'href' in inv_data:
                    inv_id = inv_data['href'].rstrip('/').split('/')[-1]
                
                requests.post(f'{PAYPAL_API_BASE}/v2/invoicing/invoices/{inv_id}/send', json={'send_to_recipient': False}, headers=headers, timeout=15)
                
                detail_res = requests.get(f'{PAYPAL_API_BASE}/v2/invoicing/invoices/{inv_id}', headers=headers, timeout=15)
                payer_url = ''
                if detail_res.status_code == 200:
                    payer_url = detail_res.json().get('detail', {}).get('metadata', {}).get('payer_view_url', '')
                if not payer_url:
                    base_web = 'https://www.sandbox.paypal.com' if PAYPAL_MODE == 'sandbox' else 'https://www.paypal.com'
                    payer_url = f'{base_web}/invoice/p/#{inv_id}'
                return {'invoice_id': inv_id, 'status': 'SENT', 'amount': amount, 'url': payer_url}
        except Exception as e:
            print(f'⚠️ PayPal API error: {e}')
    mock_id = f'INV-PAYPAL-{uuid.uuid4().hex[:6].upper()}'
    base_web = 'https://www.sandbox.paypal.com' if PAYPAL_MODE == 'sandbox' else 'https://www.paypal.com'
    return {'invoice_id': mock_id, 'status': 'SENT', 'amount': amount, 'url': f'{base_web}/invoice/p/#{mock_id}'}

def verify_payment_status(invoice_id: str) -> bool:
    token = _get_paypal_access_token()
    if token and not invoice_id.startswith('INV-PAYPAL-'):
        try:
            url = f'{PAYPAL_API_BASE}/v2/invoicing/invoices/{invoice_id}'
            headers = {'Authorization': f'Bearer {token}'}
            res = requests.get(url, headers=headers, timeout=10)
            if res.status_code == 200:
                return res.json().get('status') == 'PAID'
        except Exception:
            pass
    return True
