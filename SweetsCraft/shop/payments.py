import base64
import json
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from django.conf import settings


API_URL = 'https://api.yookassa.ru/v3'


class PaymentError(Exception):
    pass


def _request(path, method='GET', payload=None, idempotence_key=None):
    shop_id = settings.YOOKASSA_SHOP_ID
    secret_key = settings.YOOKASSA_SECRET_KEY
    if not shop_id or not secret_key:
        raise PaymentError('Оплата не настроена: добавьте ключи YooKassa в файл .env.')

    auth = base64.b64encode(f'{shop_id}:{secret_key}'.encode()).decode()
    headers = {'Authorization': f'Basic {auth}', 'Content-Type': 'application/json'}
    if idempotence_key:
        headers['Idempotence-Key'] = idempotence_key
    body = json.dumps(payload).encode() if payload is not None else None
    request = Request(f'{API_URL}{path}', data=body, headers=headers, method=method)

    try:
        with urlopen(request, timeout=20) as response:
            return json.loads(response.read().decode())
    except HTTPError as error:
        try:
            details = json.loads(error.read().decode())
            message = details.get('description')
        except (json.JSONDecodeError, UnicodeDecodeError):
            message = None
        raise PaymentError(message or 'Платёжный сервис отклонил запрос.') from error
    except (URLError, TimeoutError) as error:
        raise PaymentError('Не удалось связаться с YooKassa. Попробуйте ещё раз.') from error


def create_payment(order, return_url):
    return _request(
        '/payments',
        method='POST',
        idempotence_key=str(order.pk),
        payload={
            'amount': {'value': f'{order.total:.2f}', 'currency': 'RUB'},
            'capture': True,
            'confirmation': {'type': 'redirect', 'return_url': return_url},
            'description': f'SweetsCraft — заказ {str(order.pk)[:8]}',
            'metadata': {'order_id': str(order.pk)},
        },
    )


def get_payment(payment_id):
    return _request(f'/payments/{payment_id}')
