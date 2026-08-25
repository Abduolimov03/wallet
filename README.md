# Shaxsiy xarajatlar va budjet nazorati — Backend

Django REST Framework + PostgreSQL. Click/Payme SMS/push matnlarini avtomatik tahlil qilib, tranzaksiya sifatida yozadigan va kategoriyalaydigan backend.

## Ishga tushirish

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

cp .env.example .env   # so'ng .env ichidagi DATABASE_URL va DJANGO_SECRET_KEY ni to'ldiring
createdb wallet_db

python manage.py migrate
python manage.py seed_categories   # tizim kategoriyalari + brend qoidalarini yozadi
python manage.py createsuperuser   # admin panel uchun (ixtiyoriy)

python manage.py runserver
```

Tekshirish uchun:
- `http://127.0.0.1:8000/api/docs/` — interaktiv Swagger API hujjati
- `http://127.0.0.1:8000/admin/` — Django admin (kategoriyalar/brend qoidalari shu yerdan boshqariladi)
- `python manage.py test` — SMS parser va kategorizatsiya testlari

## Loyiha tuzilishi

```
config/                  # Django sozlamalari, root urls.py
apps/
  accounts/               # User (telefon+OTP), JWT auth
  wallets/                # Hamyonlar (naqd, karta, Click, Payme...)
  categories/              # Kategoriyalar + brend->kategoriya qoidalari (admin orqali boshqariladi)
  transactions/
    services/
      sms_parser.py         # Regex asosida summa/brend/karta/balans ajratish
      categorizer.py         # Brend -> kategoriya moslashtirish
      wallet_ledger.py        # Tranzaksiya yozish/o'chirish + hamyon balansini atomik yangilash
    views.py                # AutoParseTransactionView va TransactionViewSet
docs/
  API_AUTO_PARSE.md         # /auto-parse/ endpoint uchun to'liq JSON namunalar
  SECURITY.md               # Xavfsizlik tavsiyalari
```

## Muhim API'lar

| Endpoint | Tavsif |
|---|---|
| `POST /api/v1/auth/otp/request/` | Telefon raqamga OTP yuborish |
| `POST /api/v1/auth/otp/verify/` | OTP tasdiqlash → JWT access/refresh |
| `POST /api/v1/auth/token/refresh/` | Access tokenni yangilash |
| `POST /api/v1/auth/logout/` | Refresh tokenni bekor qilish (blacklist) |
| `GET/PATCH /api/v1/auth/me/` | O'z profili |
| `GET/POST/PATCH/DELETE /api/v1/wallets/` | Hamyonlar |
| `GET/POST/PATCH/DELETE /api/v1/categories/` | Kategoriyalar |
| `GET/POST/PATCH/DELETE /api/v1/transactions/` | Tranzaksiyalar (qo'lda kiritish) |
| `POST /api/v1/transactions/auto-parse/` | SMS/push matnini avtomatik tahlil qilib tranzaksiya yaratish — batafsil: [docs/API_AUTO_PARSE.md](docs/API_AUTO_PARSE.md) |

Xavfsizlik bo'yicha tavsiyalar: [docs/SECURITY.md](docs/SECURITY.md).

## Muhim eslatma: Regex shablonlari haqida

`apps/transactions/services/sms_parser.py` ichidagi regexlar Click/Payme/bank SMS'larining odatiy ko'rinishiga asoslangan taxminiy shablonlar — chunki bu formatlar rasman hujjatlashtirilmagan va vaqt o'tishi/bankka qarab farq qilishi mumkin. Ilova real qurilmalarda ishlatila boshlagach:

1. Kelgan xom matnlarni (`Transaction.raw_sms_text`) yig'ing.
2. Ularni `apps/transactions/tests.py` dagi `SAMPLE_SMS_TEXTS` ro'yxatiga qo'shing.
3. `python manage.py test apps.transactions` bilan tekshirib, mos kelmagan holatlar uchun `sms_parser.py` dagi regexlarni sozlang.

Parser "field-by-field" (summa, karta, balans, brend — har biri alohida, bir nechta muqobil qolip bilan) qidiradi, shuning uchun bitta maydon formati o'zgarsa ham, boshqalari ishlashda davom etadi.
