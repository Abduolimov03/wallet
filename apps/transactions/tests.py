import threading
from decimal import Decimal

from django.core.management import call_command
from django.db import connection
from django.test import TestCase, TransactionTestCase
from django.utils import timezone

from apps.accounts.models import User
from apps.categories.models import Category
from apps.wallets.models import Wallet

from .models import Transaction
from .serializers import TransactionSerializer
from .services import categorizer
from .services.sms_parser import detect_provider, normalize_amount, parse_sms
from .services.wallet_ledger import DuplicateTransactionError, record_transaction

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


class AmountBoundaryTests(TestCase):
    """Regressiya: audit 13+ xonali summa DataError bilan qulashini topgan edi."""

    def test_oversized_amount_rejected_by_normalize(self):
        self.assertIsNone(normalize_amount('9999999999999'))  # 13 xonali

    def test_oversized_amount_in_sms_does_not_parse(self):
        text = "Click: 9999999999999 so'm EVOS uchun yechib olindi."
        self.assertIsNone(parse_sms(text, sender='5959'))

    def test_amount_within_model_limit_still_parses(self):
        text = "Click: 999999999999 so'm EVOS uchun yechib olindi."  # 12 xonali - chegaraga mos
        parsed = parse_sms(text, sender='5959')
        self.assertIsNotNone(parsed)
        self.assertEqual(parsed.amount, Decimal('999999999999'))


class BalanceOrderingTests(TestCase):
    """Regressiya: balans yorlig'i summadan OLDIN kelsa, u summa deb noto'g'ri o'qilardi."""

    def test_balance_before_amount_does_not_get_parsed_as_amount(self):
        text = "Balans: 1 245 000 so'm. Click: *1234 kartangizdan 25 000 so'm EVOS uchun yechib olindi."
        parsed = parse_sms(text, sender='5959')
        self.assertIsNotNone(parsed)
        self.assertEqual(parsed.amount, Decimal('25000'))
        self.assertEqual(parsed.balance_after, Decimal('1245000'))


class ProviderDetectionTests(TestCase):
    """Regressiya: maskalangan karta raqami ('*2800') Payme markeri ('2800') bilan
    tasodifan mos kelib, provayderni noto'g'ri aniqlardi."""

    def test_masked_card_digits_do_not_trigger_false_positive_provider(self):
        text = "Karta *2800. Xarid 15 000 so'm. SOME SHOP. Balans: 90 000 so'm"
        self.assertEqual(detect_provider(text, sender=''), 'unknown')

    def test_exact_sender_match_still_detects_provider(self):
        self.assertEqual(detect_provider("har qanday matn", sender='2800'), 'payme')


class CategorizerReverseMatchTests(TestCase):
    """Regressiya: qisqa, tasodifiy bo'lak ('YA') uzun kalit so'zga ('YANDEX')
    teskari containment orqali noto'g'ri mos kelardi."""

    @classmethod
    def setUpTestData(cls):
        call_command('seed_categories')

    def test_short_fragment_does_not_reverse_match_long_keyword(self):
        category, is_confident = categorizer.categorize('YA', 'expense')
        self.assertFalse(is_confident)
        self.assertEqual(category.name, 'Boshqa xarajat')

    def test_full_keyword_still_matches_normally(self):
        category, is_confident = categorizer.categorize('YANDEX TAXI', 'expense')
        self.assertTrue(is_confident)
        self.assertEqual(category.name, 'Transport')


class _FakeRequest:
    def __init__(self, user):
        self.user = user


class TransactionSerializerValidationTests(TestCase):
    """Regressiya: manfiy/nol summa avval hech qanday xatosiz qabul qilinardi."""

    @classmethod
    def setUpTestData(cls):
        call_command('seed_categories')
        cls.user = User.objects.create_user(phone_number='+998901112233')
        cls.wallet = Wallet.objects.create(user=cls.user, name='Naqd', wallet_type='cash', balance=Decimal('10000'))
        cls.category = Category.objects.get(user__isnull=True, name='Boshqa xarajat')

    def _serializer(self, **overrides):
        data = {
            'wallet': str(self.wallet.id),
            'category': str(self.category.id),
            'transaction_type': 'expense',
            'amount': '1000.00',
            'occurred_at': timezone.now().isoformat(),
        }
        data.update(overrides)
        return TransactionSerializer(data=data, context={'request': _FakeRequest(self.user)})

    def test_negative_amount_rejected(self):
        serializer = self._serializer(amount='-5000.00')
        self.assertFalse(serializer.is_valid())
        self.assertIn('amount', serializer.errors)

    def test_zero_amount_rejected(self):
        serializer = self._serializer(amount='0.00')
        self.assertFalse(serializer.is_valid())
        self.assertIn('amount', serializer.errors)

    def test_positive_amount_accepted(self):
        serializer = self._serializer(amount='1000.00')
        self.assertTrue(serializer.is_valid(), serializer.errors)

    def test_currency_is_always_derived_from_wallet_not_client_input(self):
        usd_wallet = Wallet.objects.create(
            user=self.user, name='USD hamyon', wallet_type='other', currency='USD', balance=Decimal('100'),
        )
        serializer = self._serializer(wallet=str(usd_wallet.id), currency='UZS', amount='10.00')
        self.assertTrue(serializer.is_valid(), serializer.errors)
        txn = serializer.save()
        self.assertEqual(txn.currency, 'USD')
        usd_wallet.refresh_from_db()
        self.assertEqual(usd_wallet.balance, Decimal('90.00'))


class WalletLedgerRaceTests(TransactionTestCase):
    """Regressiya: bir xil sms_hash bilan bir vaqtda kelgan ikkita so'rov avval
    IntegrityError'ni to'g'ri ushlay olmay, TransactionManagementError bilan qulardi."""

    def test_concurrent_same_sms_hash_never_crashes_and_never_double_counts(self):
        call_command('seed_categories')
        user = User.objects.create_user(phone_number='+998900001122')
        wallet = Wallet.objects.create(user=user, name='Naqd', wallet_type='cash', balance=Decimal('0'))
        category = Category.objects.get(user__isnull=True, name='Boshqa xarajat')

        results = []
        unexpected_errors = []
        barrier = threading.Barrier(2)

        def worker():
            try:
                barrier.wait(timeout=5)
                try:
                    txn = record_transaction(
                        user=user, wallet=wallet, category=category,
                        transaction_type=Transaction.TransactionType.EXPENSE,
                        amount=Decimal('1000'), occurred_at=timezone.now(),
                        source=Transaction.Source.MANUAL, sms_hash='race-test-hash',
                    )
                    results.append(('created', txn.id))
                except DuplicateTransactionError as exc:
                    results.append(('duplicate', exc.existing_transaction.id))
            except Exception as exc:  # aynan kutilmagan xatolarni ushlab qolish maqsadi
                unexpected_errors.append(exc)
            finally:
                connection.close()

        threads = [threading.Thread(target=worker) for _ in range(2)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        self.assertEqual(unexpected_errors, [], f"Kutilmagan xatolar: {unexpected_errors}")
        self.assertEqual(sorted(status for status, _ in results), ['created', 'duplicate'])
        self.assertEqual(Transaction.objects.filter(sms_hash='race-test-hash').count(), 1)
