"""
Click/Payme (va ular ortidagi Uzcard/Humo bank) tranzaksiya SMS/push matnlarini tahlil qiluvchi modul.

Diqqat: Click va Payme aniq SMS shabloni hech qayerda rasman hujjatlashtirilmagan va
bank/operatorga qarab farq qilishi mumkin. Shu sabab bitta "qattiq" regex shablon o'rniga,
har bir maydon (summa, karta, balans, brend) mustaqil ravishda, bir nechta muqobil qoliplar
bilan qidiriladi. Bu format biroz o'zgarganda ham parser ishlashda davom etadi.

Ishlab chiqishda birinchi navbatda `tests.py` dagi SAMPLE_SMS_TEXTS ro'yxatini haqiqiy
qurilmadan olingan matnlar bilan to'ldirib, shu yerdagi regexlarni sozlab chiqish tavsiya etiladi.
"""
import re
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import Optional

from django.conf import settings

from apps.transactions.models import Transaction

NUMBER = r"\d(?:[\d\s ',.]*\d)?"
CURRENCY = r"(?:so['‘’ʻʼ]?m|UZS)"

AMOUNT_PATTERNS = [
    re.compile(rf"(?P<amount>{NUMBER})\s*{CURRENCY}", re.IGNORECASE),
]
CARD_PATTERNS = [
    re.compile(r"\*{1,2}\s?(?P<card>\d{4})\b"),
]
BALANCE_PATTERNS = [
    re.compile(rf"(?:Balans|Qoldiq|Ostatok|Баланс)\s*[:\-]?\s*(?P<balance>{NUMBER})\s*{CURRENCY}", re.IGNORECASE),
]
MERCHANT_PATTERNS = [
    # "... 25 000 so'm EVOS uchun yechib olindi" -> "uchun" so'zidan oldingi brend
    re.compile(rf"{CURRENCY}\s+(?P<merchant>[A-Za-z0-9Ѐ-ӿ][A-Za-z0-9Ѐ-ӿ.\-' ]{{1,40}}?)\s+uchun\b", re.IGNORECASE),
    # "Do'kon: EVOS" / "Merchant: EVOS" / "Qabul qiluvchi: EVOS"
    re.compile(r"(?:Do'kon|Doʻkon|Merchant|Qabul qiluvchi)\s*[:\-]\s*(?P<merchant>[^.\n,]{2,40})", re.IGNORECASE),
    # summa+valyutadan keyin, nuqta yoki "Balans" so'zigacha bo'lgan katta harfli brend nomi
    re.compile(rf"{CURRENCY}[.,]?\s+(?P<merchant>[A-Z0-9][A-Z0-9.\-' ]{{1,30}}?)\s*(?:\.|,|Balans|Qoldiq|$)"),
]

INCOME_KEYWORDS = ["TUSHDI", "QABUL QILINDI", "ZACHISLENIE", "ЗАЧИСЛЕНИЕ", "KIRIM"]

MERCHANT_STOPWORDS = {
    "SMS", "UZS", "SOM", "SO'M", "SOʻM", "BALANS", "QOLDIQ", "KARTA", "CLICK", "PAYME",
    "UCHUN", "KARTANGIZDAN", "TOLOV", "TO'LOV", "XARID",
}


@dataclass
class ParsedSMS:
    provider: str
    transaction_type: str
    amount: Decimal
    merchant_name: str
    card_last_four: Optional[str]
    balance_after: Optional[Decimal]
    is_merchant_confident: bool


# Transaction.amount: max_digits=14, decimal_places=2 -> eng ko'p 12 xonali butun qism.
# Shundan katta qiymat bazaga yozilganda DataError (numeric field overflow) bilan qulaydi,
# shuning uchun bu chegara manba nuqtasida (parsing bosqichida) tekshiriladi.
MAX_PARSEABLE_AMOUNT = Decimal(10) ** 12


def normalize_amount(raw: str) -> Decimal:
    # oddiy va uzilmas bo'shliqlarni, minglik ajratuvchi sifatida ishlatiladigan apostrofni tozalaymiz
    cleaned = re.sub(r"[\s\u00a0\u202f']", '', raw.strip())
    if ',' in cleaned and '.' in cleaned:
        if cleaned.rfind(',') > cleaned.rfind('.'):
            cleaned = cleaned.replace('.', '').replace(',', '.')
        else:
            cleaned = cleaned.replace(',', '')
    elif ',' in cleaned:
        integer_part, _, frac = cleaned.partition(',')
        cleaned = f"{integer_part}.{frac}" if len(frac) == 2 else cleaned.replace(',', '')
    try:
        value = Decimal(cleaned)
    except InvalidOperation:
        return None
    if value >= MAX_PARSEABLE_AMOUNT:
        return None
    return value


def detect_provider(text: str, sender: str = '') -> str:
    sender_norm = (sender or '').strip().upper()
    text_upper = text.upper()
    for provider, markers in settings.SMS_PROVIDER_SENDERS.items():
        for marker in markers:
            marker_norm = marker.strip().upper()
            if not marker_norm:
                continue
            if marker_norm == sender_norm:
                return provider
            # Raqamli markerlar (jo'natuvchi raqami, masalan '2800') faqat aniq 'sender'
            # maydoni bilan solishtiriladi. Matn ichida erkin qidirilsa, masalan maskalangan
            # karta oxiri "*2800" ham shu raqamni o'z ichiga oladi va provayderni
            # noto'g'ri aniqlashga olib keladi. Brend nomlari ("Click", "Payme") esa xabar
            # matnida erkin qidirilishi xavfsiz — tasodifan mos kelish ehtimoli past.
            if not marker_norm.isdigit() and marker_norm in text_upper:
                return provider
    return 'unknown'


def detect_transaction_type(text: str) -> str:
    upper = text.upper()
    if any(keyword in upper for keyword in INCOME_KEYWORDS):
        return Transaction.TransactionType.INCOME
    return Transaction.TransactionType.EXPENSE


def _first_match(patterns, text, group):
    for pattern in patterns:
        match = pattern.search(text)
        if match:
            value = match.group(group).strip(" .,—-")
            if value:
                return value
    return None


def _first_amount_match(text, exclude_span=None):
    """Birinchi summa+valyuta moslashuvini qaytaradi, lekin balans yorlig'i egallagan
    span bilan kesishgan moslashuvlarni o'tkazib yuboradi (masalan "Balans: 1 245 000 so'm"
    matnda summadan OLDIN kelsa, u summa deb noto'g'ri qabul qilinmasligi uchun)."""
    for pattern in AMOUNT_PATTERNS:
        for match in pattern.finditer(text):
            if exclude_span and match.start() < exclude_span[1] and match.end() > exclude_span[0]:
                continue
            value = match.group('amount').strip(" .,—-")
            if value:
                return value
    return None


def _extract_merchant(text: str):
    for pattern in MERCHANT_PATTERNS:
        match = pattern.search(text)
        if match:
            candidate = match.group('merchant').strip(" .,'—-")
            if candidate and candidate.upper() not in MERCHANT_STOPWORDS:
                return candidate, True

    for token in re.findall(r"[A-Z][A-Z0-9]{2,20}", text):
        if token not in MERCHANT_STOPWORDS:
            return token.title(), False

    return '', False


def parse_sms(text: str, sender: str = '') -> Optional[ParsedSMS]:
    if not text or not text.strip():
        return None

    provider = detect_provider(text, sender)

    balance_match = None
    for pattern in BALANCE_PATTERNS:
        balance_match = pattern.search(text)
        if balance_match:
            break

    raw_amount = _first_amount_match(text, exclude_span=balance_match.span() if balance_match else None)
    if raw_amount is None:
        return None
    amount = normalize_amount(raw_amount)
    if amount is None or amount <= 0:
        return None

    balance_after = None
    if balance_match:
        raw_balance = balance_match.group('balance').strip(" .,—-")
        balance_after = normalize_amount(raw_balance) if raw_balance else None

    card_last_four = _first_match(CARD_PATTERNS, text, 'card')
    merchant_name, is_merchant_confident = _extract_merchant(text)
    transaction_type = detect_transaction_type(text)

    return ParsedSMS(
        provider=provider,
        transaction_type=transaction_type,
        amount=amount,
        merchant_name=merchant_name,
        card_last_four=card_last_four,
        balance_after=balance_after,
        is_merchant_confident=is_merchant_confident,
    )
