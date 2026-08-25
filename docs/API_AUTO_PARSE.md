# `POST /api/v1/transactions/auto-parse/`

Flutter background-service Click/Payme SMS yoki Push-bildirishnoma matnini shu endpoint'ga yuboradi. Backend matnni tahlil qiladi, summasi/brendini ajratadi, kategoriyani avtomatik tanlaydi, hamyonni (karta oxirgi 4 raqami orqali) aniqlaydi va tranzaksiya sifatida saqlaydi.

Interaktiv Swagger UI: server ishga tushgach `http://<host>/api/docs/` da to'liq OpenAPI sxemasi mavjud (`drf-spectacular` orqali avtomatik generatsiya qilinadi).

## Autentifikatsiya

```
Authorization: Bearer <access_token>
```

`Content-Type: application/json`

## So'rov (Request)

| Maydon | Turi | Majburiymi | Izoh |
|---|---|---|---|
| `raw_text` | string | ✅ | SMS yoki Push-bildirishnomaning to'liq, xom matni. |
| `sender` | string | ⬜ | SMS jo'natuvchi raqam/nom (masalan `"5959"`, `"2800"`, yoki push uchun `"Click"`/`"Payme"`). Provayderni aniqlashda yordam beradi. |
| `received_at` | string (ISO 8601) | ⬜ | Xabar telefon ekranida qachon paydo bo'lgani. Berilmasa — server vaqti ishlatiladi. |
| `wallet_id` | string (UUID) | ⬜ | Qaysi hamyonga yozish kerakligi aniq bo'lsa (masalan foydalanuvchi UI'da tanlagan bo'lsa). Berilmasa, backend karta raqami/provayder asosida o'zi topadi. |

Query parametr: `?preview=true` — hech narsa saqlamasdan, faqat tahlil natijasini ko'rsatadi (foydalanuvchiga "Tasdiqlaysizmi?" degan sheet ko'rsatish uchun qulay).

### Namuna so'rov

```json
POST /api/v1/transactions/auto-parse/
Authorization: Bearer eyJhbGciOiJIUzI1NiIs...

{
  "raw_text": "Click: *1234 kartangizdan 25 000 so'm EVOS uchun yechib olindi. Balans: 1 245 000 so'm",
  "sender": "5959",
  "received_at": "2026-08-25T21:48:59.830142+05:00"
}
```

## Javoblar (Response)

### 201 — yangi tranzaksiya yaratildi

```json
{
  "status": "created",
  "transaction": {
    "id": "9f0fc363-501a-4191-898f-37f825014104",
    "wallet": "da21f521-1580-40cb-bc90-cdc6b5a12fb3",
    "wallet_detail": {
      "id": "da21f521-1580-40cb-bc90-cdc6b5a12fb3",
      "name": "Uzcard",
      "wallet_type": "card",
      "card_last_four": "1234",
      "balance": "1220000.00",
      "currency": "UZS",
      "color": "#4C6FFF",
      "icon": "wallet",
      "is_default": false,
      "is_active": true,
      "created_at": "2026-08-25T21:47:50.081735+05:00",
      "updated_at": "2026-08-25T21:48:59.874562+05:00"
    },
    "category": "547b1bdf-a507-4066-91fb-ad54136a8b10",
    "category_detail": {
      "id": "547b1bdf-a507-4066-91fb-ad54136a8b10",
      "name": "Kafe va restoran",
      "category_type": "expense",
      "icon": "coffee",
      "color": "#FF9500",
      "is_system": true,
      "is_mine": false,
      "created_at": "2026-08-25T21:48:46.672924+05:00"
    },
    "transaction_type": "expense",
    "amount": "25000.00",
    "currency": "UZS",
    "merchant_name": "EVOS",
    "description": "",
    "occurred_at": "2026-08-25T21:48:59.830142+05:00",
    "source": "auto_click",
    "is_auto_categorized": true,
    "needs_review": false,
    "created_at": "2026-08-25T21:48:59.869900+05:00"
  },
  "parsed": {
    "provider": "click",
    "transaction_type": "expense",
    "amount": "25000",
    "merchant_name": "EVOS",
    "card_last_four": "1234",
    "balance_after": "1245000",
    "is_merchant_confident": true,
    "is_category_confident": true,
    "suggested_category": "Kafe va restoran"
  }
}
```

Flutter tomonda: `needs_review: true` bo'lsa, kategoriya past ishonch bilan tanlangan — foydalanuvchiga "kategoriyani tasdiqlang" degan kichik bildirishnoma ko'rsatish tavsiya etiladi.

### 200 — takroriy SMS (allaqachon yozilgan)

Fon jarayoni bir xil SMS'ni ikki marta yuborishi mumkin (masalan qurilma qayta ishga tushganda). Backend `sms_hash` orqali buni aniqlaydi va **hamyon balansini ikkinchi marta o'zgartirmaydi** — mavjud tranzaksiyani qaytaradi:

```json
{
  "status": "duplicate",
  "transaction": { "...": "yuqoridagi kabi, allaqachon mavjud tranzaksiya" }
}
```

### 200 — `?preview=true` (saqlanmadi, faqat tahlil)

```json
{
  "status": "preview",
  "parsed": {
    "provider": "payme",
    "transaction_type": "expense",
    "amount": "45000",
    "merchant_name": "YANDEX TAXI",
    "card_last_four": "9999",
    "balance_after": "300000",
    "is_merchant_confident": true,
    "is_category_confident": true,
    "suggested_category": "Transport"
  }
}
```

### 422 — matndan summani aniqlab bo'lmadi

Xabar tranzaksiya haqida emas (reklama, oddiy SMS va h.k.) yoki format kutilmagan bo'lsa:

```json
{
  "status": "unparsed",
  "detail": "SMS matnidan summani aniqlab bo'lmadi."
}
```

Flutter bu holatda tranzaksiya yaratmasligi, lekin xohlasa xom matnni "qo'lda tekshirish" navbatiga qo'yishi mumkin.

### 400 — mos hamyon topilmadi

`wallet_id` berilmagan, karta raqami hech qaysi hamyonga mos kelmagan va provayder (click/payme) ham aniqlanmagan holatda (masalan noma'lum bank SMS'i):

```json
{
  "status": "wallet_not_found",
  "detail": "Mos hamyon topilmadi. 'wallet_id' yuboring yoki avval hamyon yarating.",
  "parsed": { "...": "baribir tahlil natijasi qaytariladi" }
}
```

### 401 — token yo'q yoki eskirgan

Standart DRF/SimpleJWT formatida: `{"detail": "Given token not valid for any token type", ...}`.

### 429 — juda ko'p so'rov

`auto_parse` throttle scope: soatiga 120 so'rov/foydalanuvchi (`settings.py` dagi `REST_FRAMEWORK.DEFAULT_THROTTLE_RATES`).

## Amaliy eslatma (Flutter ↔ Backend kelishuvi)

1. **Faqat xom matnni yuboring** — Flutter tomonda regex/parsing qilish shart emas, buni backend qiladi. Bu format o'zgarganda faqat backendni yangilash kifoya (ilova relizini kutish shart emas).
2. **Xatoni jim yutmang**: `422`/`400` kelsa, matnni lokal navbatga saqlab, foydalanuvchiga "aniqlanmadi" holatini ko'rsating — pulni yo'qotmaslik muhim.
3. **Idempotentlik**: bir xil matnni qayta yuborishdan qo'rqmang — backend takrorlanishni o'zi bloklaydi (`status: "duplicate"`).
4. **`sender` maydonini iloji boricha yuboring** — bu Click/Payme'ni aniq ajratishga yordam beradi (push-bildirishnomada jo'natuvchi raqam bo'lmasa, ilova nomini yuboring, masalan `"Click"`).
