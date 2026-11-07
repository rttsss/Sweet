# SweetsCraft

Сайт кондитерской на Django: каталог, профили пользователей, отзывы, бонусная игра, корзина и оформление заказов через YooKassa.

## Локальный запуск

```bash
cd SweetsCraft
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Откройте `http://127.0.0.1:8000/`. Товары и варианты цен можно добавить через `/admin/`.

Перед запуском задайте в `SweetsCraft/.env` собственный `DJANGO_SECRET_KEY`. Для реальных платежей также заполните `YOOKASSA_SHOP_ID` и `YOOKASSA_SECRET_KEY`; без этих значений оформление заказа сообщит, что оплата не настроена.
