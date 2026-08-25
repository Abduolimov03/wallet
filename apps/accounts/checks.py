from django.conf import settings
from django.core.checks import Warning, register


@register()
def sms_backend_check(app_configs, **kwargs):
    # Warning (Error emas): DEBUG=False bo'lishi har doim "bu production" degani emas —
    # masalan `manage.py test` ham DEBUG'ni majburan False qiladi. Error darajasi bu holatlarda
    # butun buyruqni (jumladan testlarni) to'xtatib qo'yardi. Warning esa bloklamaydi, lekin
    # har bir `check`/`test`/`runserver`da (nafaqat `--deploy`da) ko'rinadi — chunki asl maqsad
    # buni HECH QACHON sukut bo'yicha o'tkazib yubormaslik edi.
    errors = []
    if not settings.DEBUG and settings.SMS_PROVIDER_BACKEND.endswith('ConsoleSMSBackend'):
        errors.append(
            Warning(
                "SMS_PROVIDER_BACKEND hali ConsoleSMSBackend'ga ishora qilmoqda (DEBUG=False bo'lsa ham).",
                hint=(
                    "ConsoleSMSBackend OTP kodini oddiy log'ga yozadi (plaintext) — production'da "
                    "haqiqiy SMS-provayder (masalan Eskiz.uz) bilan almashtiring: .env dagi "
                    "SMS_PROVIDER_BACKEND o'zgaruvchisini to'g'ri klassga o'zgartiring."
                ),
                id='accounts.W001',
            )
        )
    return errors
