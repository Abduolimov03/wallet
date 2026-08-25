# Xavfsizlik bo'yicha tavsiyalar

Bu loyiha moliyaviy ma'lumotlar (xarajat/daromad, karta oxiri, balans) bilan ishlaydi. Quyida nima **allaqachon kodda amalga oshirilgani** va production'ga chiqishdan oldin **operatsion darajada nima qilish kerakligi** ko'rsatilgan.

## 1. Karta ma'lumotlari — umuman saqlamang

`Wallet.card_last_four` maydonida faqat **kartaning oxirgi 4 raqami** saqlanadi ([apps/wallets/models.py](../apps/wallets/models.py)) — to'liq karta raqami (PAN), CVV yoki track-data hech qachon backend'ga kelmasligi va saqlanmasligi kerak. Bu, birinchidan, kerak ham emas (Click/Payme/bank o'zi to'lovni qayta ishlaydi, bizga faqat natija — SMS matni kifoya), ikkinchidan PCI DSS talablari doirasiga tushib qolishning oldini oladi. Flutter tomonda ham to'liq karta raqamini kiritish/saqlash formasi bo'lmasin.

## 2. OTP kodlar

- Kod bazada **hash qilingan holda** saqlanadi (`PhoneOTP.set_code`/`check_code`, Django'ning `make_password`/`check_password` orqali) — plaintext emas.
- Amal qilish muddati qisqa (`OTP_TTL_SECONDS = 300`, ya'ni 5 daqiqa) va urinishlar soni cheklangan (`OTP_MAX_ATTEMPTS = 5`).
- `RequestOTPView`/`VerifyOTPView` uchun alohida throttle scope'lar bor (`otp_request`: 5/soat, `otp_verify`: 10/soat) — SMS narxi va brute-force xavfi tufayli bu **muhim**: 6 xonali kod maydoni kichik (10⁶), shuning uchun asosiy himoya hash algoritmi emas, balki throttling + urinish limiti + qisqa TTL hisoblanadi.
- Bu IP-bo'yicha throttle yagona emas: `_phone_otp_request_allowed()` ([apps/accounts/views.py](../apps/accounts/views.py)) telefon raqamining o'ziga bog'langan alohida limit ham qo'yadi (standart: 5/soat) — turli IP'lardan (masalan botnet) bitta raqamga qarshi tarqoq hujum shu bilan to'xtatiladi.
- `VerifyOTPView` kod tekshirish/urinish sonini oshirish bosqichini `select_for_update()` bilan qulflaydi — bir vaqtda kelgan ikkita so'rov bir xil eski `attempts` qiymatini o'qib, ikkalasi ham +1 yozib, samarali urinish limitini oshirib yuborishining oldini oladi.
- `debug_code` maydoni javobda faqat `DEBUG=True` bo'lgandagina qaytadi ([apps/accounts/views.py](../apps/accounts/views.py)) — production'da (`DJANGO_DEBUG=False`) bu maydon avtomatik yo'qoladi. Shu bilan birga, production SMS backend (masalan Eskiz.uz integratsiyasi) logiga ham real OTP kodni yozmang — `ConsoleSMSBackend` faqat dev uchun. `DEBUG=False` bo'lganda ham `SMS_PROVIDER_BACKEND` hali `ConsoleSMSBackend`ga ishora qilsa, Django system check (`accounts.W001`, [apps/accounts/checks.py](../apps/accounts/checks.py)) `manage.py check`/`runserver` har safar ogohlantiradi — bu sozlamani deploy paytida unutib qoldirmaslik uchun.

## 3. Transport va sessiya xavfsizligi

- `DEBUG=False` bo'lganda `SECURE_SSL_REDIRECT`, `SESSION_COOKIE_SECURE`, `CSRF_COOKIE_SECURE`, HSTS avtomatik yoqiladi ([config/settings.py](../config/settings.py)). Production serverni **faqat HTTPS** ortida joylashtiring (Let's Encrypt yoki bulut provayder sertifikati).
- JWT access token muddati qisqa (30 daqiqa), refresh token rotatsiya qilinadi va eski refresh token blacklist'ga tushadi (`ROTATE_REFRESH_TOKENS`, `BLACKLIST_AFTER_ROTATION`) — token o'g'irlansa ham amal qilish muddati cheklangan.
- Flutter tomonda tokenlarni **Keychain (iOS) / Keystore (Android)** orqali saqlang (`flutter_secure_storage`), oddiy `SharedPreferences`'da emas.
- Ishlab chiqarishda mobil ilova bilan backend orasida **SSL pinning** qo'shishni ko'rib chiqing — moliyaviy trafik uchun qo'shimcha himoya qatlami.
- `POST /api/v1/auth/logout/` refresh tokenni blacklist qiladi (`token_blacklist` app) — o'g'irlangan/qurilma yo'qolgan holatda token 30 kunlik tabiiy muddatini kutmasdan darhol bekor qilinishi mumkin.
- Throttle (`ScopedRateThrottle`) va OTP hisoblagichlari standart holatda `LocMemCache`da saqlanadi — bu bitta process ichida ishlaydi, lekin bir nechta gunicorn/uwsgi worker yoki serverga tarqatilganda limitlar **umumiy bo'lmaydi** (har bir worker o'z hisobini yuritadi). Production'da `.env`dagi `CACHE_URL=rediscache://host:6379/1` ni o'rnating ([config/settings.py](../config/settings.py), `redis` paketi `requirements.txt`da bor) — shunda limitlar barcha workerlar orasida haqiqatda umumiy bo'ladi.

## 4. Ma'lumotlar bazasi

- Barcha pul summalari `DecimalField` orqali saqlanadi (hech qayerda `float` ishlatilmagan) — floating-point yaxlitlash xatolaridan himoya.
- `Transaction.amount` musbat bo'lishi DB darajasida `CheckConstraint` bilan kafolatlangan (`transaction_amount_positive`) — manfiy summa ledger yo'nalishini teskarisiga aylantirib, balansni buzishi mumkin edi.
- `Transaction.currency` har doim yozilayotgan hamyonning valyutasidan olinadi (`wallet_ledger.record_transaction`) — klient boshqa valyuta yuborsa ham e'tiborga olinmaydi, shu bilan konversiyasiz aralash-valyuta balans buzilishining oldi olinadi.
- Tizim (default) kategoriyalari uchun ham nom+tur takrorlanmasligi `UniqueConstraint(..., nulls_distinct=False)` bilan ta'minlangan — standart SQL xatti-harakati (`NULL != NULL`) bo'yicha bunday takror bloklanmas edi.
- Foydalanuvchi/hamyon/kategoriya/tranzaksiya PK'lari — ketma-ket integer emas, **UUID** ([apps/*/models.py](../apps)). Bu tashqi API orqali ID'larni "sanab" boshqa foydalanuvchi ma'lumotini taxmin qilishni qiyinlashtiradi (IDOR xavfini kamaytiradi) — ammo bu obyekt darajasidagi ruxsat tekshiruvining (`get_queryset` da `user=request.user` filtri) o'rnini bosmaydi, ular birga ishlaydi.
- `Transaction.wallet`/`category` — `on_delete=PROTECT`: hamyon yoki kategoriya tarixi bor tranzaksiyalar bilan tasodifan o'chirilmaydi.
- Production DB foydalanuvchisi **superuser bo'lmasin** — faqat kerakli schema'ga `CONNECT`/`SELECT`/`INSERT`/`UPDATE`/`DELETE` huquqi bilan alohida rol yarating; migratsiya uchun alohida, kengroq huquqli rol ishlating.
- DB ulanishi production'da SSL orqali bo'lsin (`DATABASE_URL`ga `?sslmode=require` qo'shing — hosting provayderga qarab).
- Zaxira nusxalar (backup) ham shifrlangan holda saqlansin va kimlar kirish huquqiga ega ekani cheklansin.

## 5. `raw_sms_text` — maxfiylikni minimallashtirish

`Transaction.raw_sms_text` xato tuzatish/tekshirish uchun saqlanadi, lekin unda balans va karta oxiri kabi nozik ma'lumot bo'ladi. Tavsiyalar:
- Django admin'da bu maydonga faqat kerakli xodimlar kirsin (staff ruxsatlarini nozik sozlang, `is_superuser` ni kamdan-kam bering).
- Parser barqarorligi tasdiqlangach (real qurilmalardan yetarlicha namuna yig'ilgach), `raw_sms_text`'ni ma'lum muddatdan (masalan 90 kun) so'ng avtomatik tozalaydigan davriy vazifa (Celery beat / cron) qo'shishni ko'rib chiqing — faqat tuzilgan (`amount`, `merchant_name`, ...) ma'lumot saqlanib qoladi.

## 6. Admin panel

- `/admin/` manzilini production'da nostandart yo'lga o'zgartiring (masalan `/backoffice-x7q/`).
- Admin foydalanuvchilar uchun 2FA (`django-otp` yoki shunga o'xshash) qo'shing — admin orqali barcha foydalanuvchilarning moliyaviy ma'lumotiga kirish mumkin.
- Iloji bo'lsa, admin panelni faqat VPN/ofis IP range'idan ochiq qiling (reverse-proxy darajasida IP allowlist).

## 7. Maxfiy kalitlar

- `.env` fayli `.gitignore`'da (repo'ga hech qachon tushmaydi). `.env.example` faqat namuna/placeholder qiymatlarni o'z ichiga oladi.
- Production sirlarini (`DJANGO_SECRET_KEY`, DB parol, SMS-provayder API kaliti) kod bazasidan tashqarida — secret manager (AWS Secrets Manager, HashiCorp Vault, yoki hech bo'lmaganda CI/CD'ning shifrlangan environment o'zgaruvchilari) orqali bering.
- Agar biror sir tasodifan commit qilinsa yoki oshkor bo'lsa — uni "o'chirish" emas, **darhol almashtirish (rotate)** kerak.

## 8. O'zbekiston qonunchiligi — ma'lumotlarni joylashtirish

O'zbekistonning "Shaxsga doir ma'lumotlar to'g'risida"gi qonuniga ko'ra, O'zbekiston fuqarolarining shaxsiy ma'lumotlari (bunga telefon raqami, moliyaviy tranzaksiyalar ham kiradi) qayta ishlanadigan serverlar **O'zbekiston hududida** joylashgan bo'lishi talab qilinishi mumkin. Bu — huquqiy masala, aniq talablarni yurist bilan tasdiqlang, lekin hosting provayderni tanlashda (masalan xorijiy bulut vs. mahalliy data-markaz) shu holatni boshida hisobga oling — keyinroq ma'lumotlarni ko'chirish ancha qimmatga tushadi.

## 9. Kod darajasidagi qo'shimcha choralar

- Barcha `ViewSet`/`APIView`'lar `request.user` bo'yicha filtrlanadi (masalan [apps/transactions/views.py](../apps/transactions/views.py) dagi `get_queryset`) — boshqa foydalanuvchi ma'lumotiga to'g'ridan-to'g'ri ID orqali kirish imkonsiz.
- `DEFAULT_PERMISSION_CLASSES = IsAuthenticated` global sozlangan ([config/settings.py](../config/settings.py)) — yangi endpoint qo'shilganda ham "unutib" ochiq qoldirish xavfi kamayadi; faqat OTP so'rash/tasdiqlash aniq `AllowAny` deb belgilangan.
- `Transaction` yozuvlarida ledger (hamyon balansi) o'zgarishi doim `select_for_update()` bilan bitta atomik tranzaksiya ichida bajariladi ([apps/transactions/services/wallet_ledger.py](../apps/transactions/services/wallet_ledger.py)) — parallel so'rovlarda balans race condition'siz to'g'ri hisoblanadi.
- `sms_hash` + DB darajasidagi `UniqueConstraint` orqali takroriy tranzaksiya ikki qatlamda (ilova darajasida tez tekshiruv + baza darajasida kafolat) bloklanadi. Bazadagi yozuv (INSERT) ichki `transaction.atomic()` (savepoint) bilan o'ralgan — shunda poyga holatida `IntegrityError` ro'y bersa, faqat shu savepoint bekor bo'ladi va tashqi so'rov "duplicate" javobini toza qaytara oladi (aks holda butun so'rov 500 xato bilan qulardi). Bu haqiqiy ikki oqimli poyga sinovi bilan tekshirilgan — [apps/transactions/tests.py](../apps/transactions/tests.py) dagi `WalletLedgerRaceTests`.
- Django admin orqali `Transaction.amount`/`wallet`/`transaction_type` va `Wallet.balance` **tahrirlab bo'lmaydi** ([apps/transactions/admin.py](../apps/transactions/admin.py), [apps/wallets/admin.py](../apps/wallets/admin.py)) — aks holda admin ledger'ni (`wallet_ledger.py`) chetlab o'tib, balansni tranzaksiya tarixisiz o'zgartirib qo'yishi mumkin edi. Admin'dan tranzaksiya o'chirilganda ham `reverse_transaction()` avtomatik chaqiriladi.
