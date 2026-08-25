from decimal import Decimal

from django.core.management import call_command
from django.test import TestCase

from .services import categorizer
from .services.sms_parser import normalize_amount, parse_sms

# Haqiqiy qurilmadan olingan SMS/push matnlarini shu ro'yxatga qo'shib,
# `python manage.py test apps.transactions` bilan regexlarni tekshirib turing.
SAMPLE_SMS_TEXTS = [
    {
        'text': "Click: *1234 kartangizdan 25 000 so'm EVOS uchun yechib olindi. Balans: 1 245 000 so'm",
        'sender': '5959',
        'expected_amount': Decimal('25000'),
        'expected_card': '1234',
        'expected_balance': Decimal('1245000'),
        'expected_merchant_contains': 'EVOS',
        'expected_provider': 'click',
        'expected_category': 'Kafe va restoran',
    },
    {
        'text': "Payme: *5678 kartangizdan 45 000 so'm YANDEX TAXI uchun yechildi. Qoldiq: 320 000 so'm",
        'sender': '2800',
        'expected_amount': Decimal('45000'),
        'expected_card': '5678',
        'expected_balance': Decimal('320000'),
        'expected_merchant_contains': 'YANDEX',
        'expected_provider': 'payme',
        'expected_category': 'Transport',
    },
    {
        'text': "Karta *9012. Xarid 120 000 so'm. KORZINKA. Balans: 560 000 so'm",
        'sender': '',
        'expected_amount': Decimal('120000'),
        'expected_card': '9012',
        'expected_balance': Decimal('560000'),
        'expected_merchant_contains': 'KORZINKA',
        'expected_provider': 'unknown',
        'expected_category': 'Oziq-ovqat',
    },
]


class NormalizeAmountTests(TestCase):
    def test_space_grouped(self):
        self.assertEqual(normalize_amount("25 000"), Decimal('25000'))

    def test_apostrophe_grouped(self):
        self.assertEqual(normalize_amount("25'000"), Decimal('25000'))

    def test_comma_as_decimal_separator(self):
        self.assertEqual(normalize_amount("150 000,50"), Decimal('150000.50'))

    def test_dot_decimal_with_comma_thousands(self):
        self.assertEqual(normalize_amount("45,000.00"), Decimal('45000.00'))


class ParseSMSTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command('seed_categories')

    def test_sample_messages_are_parsed_and_categorized_correctly(self):
        for sample in SAMPLE_SMS_TEXTS:
            with self.subTest(text=sample['text']):
                parsed = parse_sms(sample['text'], sender=sample['sender'])

                self.assertIsNotNone(parsed)
                self.assertEqual(parsed.amount, sample['expected_amount'])
                self.assertEqual(parsed.card_last_four, sample['expected_card'])
                self.assertEqual(parsed.balance_after, sample['expected_balance'])
                self.assertIn(sample['expected_merchant_contains'], parsed.merchant_name.upper())
                self.assertEqual(parsed.provider, sample['expected_provider'])

                category, is_confident = categorizer.categorize(parsed.merchant_name, parsed.transaction_type)
                self.assertTrue(is_confident)
                self.assertEqual(category.name, sample['expected_category'])

    def test_unparseable_text_returns_none(self):
        self.assertIsNone(parse_sms("Salom, bu oddiy matn, tranzaksiya emas."))

    def test_unknown_merchant_falls_back_to_other_category(self):
        category, is_confident = categorizer.categorize('NOMALUM BREND MMXCIX', 'expense')
        self.assertFalse(is_confident)
        self.assertEqual(category.name, 'Boshqa xarajat')
