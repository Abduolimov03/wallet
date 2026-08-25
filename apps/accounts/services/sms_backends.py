import logging

logger = logging.getLogger('accounts.otp')


class BaseSMSBackend:
    def send(self, phone_number, message):
        raise NotImplementedError


class ConsoleSMSBackend(BaseSMSBackend):
    """Development uchun: real SMS yubormaydi, faqat log qiladi."""

    def send(self, phone_number, message):
        logger.info("SMS -> %s: %s", phone_number, message)


class EskizSMSBackend(BaseSMSBackend):
    """
    Production uchun namuna: eskiz.uz (yoki Play Mobile) API integratsiyasi.
    EskizSMS ma'lumotlari .env orqali beriladi, token cache'da saqlanadi.
    Haqiqiy loyihada bu klass https://eskiz.uz/api ga mos to'ldiriladi.
    """

    def send(self, phone_number, message):
        raise NotImplementedError(
            "EskizSMSBackend hali ulanmagan. eskiz.uz/Play Mobile API kalitlarini "
            ".env ga qo'shib, shu klassni to'ldiring."
        )
