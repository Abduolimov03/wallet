from django.db import IntegrityError, transaction

from apps.transactions.models import Transaction
from apps.wallets.models import Wallet


class DuplicateTransactionError(Exception):
    def __init__(self, existing_transaction):
        self.existing_transaction = existing_transaction
        super().__init__("Bu tranzaksiya avval qayd etilgan (sms_hash takrorlandi).")


def _signed_delta(transaction_type, amount, sign=1):
    direction = 1 if transaction_type == Transaction.TransactionType.INCOME else -1
    return direction * sign * amount


def record_transaction(
    *, user, wallet, category, transaction_type, amount, occurred_at, source,
    merchant_name='', description='', raw_sms_text='', sms_hash=None,
    balance_after=None, is_auto_categorized=False, needs_review=False,
):
    """Tranzaksiyani yozadi va hamyon balansini bitta atomik amalda yangilaydi.

    Valyuta har doim hamyonning o'zidan olinadi (currency parametri qabul qilinmaydi) —
    aks holda tranzaksiya boshqa valyutada bo'lib, konversiyasiz balansga qo'shilib ketishi mumkin.
    """
    with transaction.atomic():
        if sms_hash:
            existing = Transaction.objects.filter(user=user, sms_hash=sms_hash).first()
            if existing:
                raise DuplicateTransactionError(existing)

        locked_wallet = Wallet.objects.select_for_update().get(pk=wallet.pk)

        try:
            # Ichki atomic() — savepoint yaratadi, shunda IntegrityError (masalan
            # sms_hash poyga holatida takrorlansa) faqat shu savepoint'gacha qaytaradi
            # va tashqi tranzaksiya (pastdagi qayta qidiruv so'rovi bilan) buzilmay qoladi.
            with transaction.atomic():
                txn = Transaction.objects.create(
                    user=user, wallet=locked_wallet, category=category,
                    transaction_type=transaction_type, amount=amount, currency=locked_wallet.currency,
                    merchant_name=merchant_name, description=description, occurred_at=occurred_at,
                    source=source, raw_sms_text=raw_sms_text, sms_hash=sms_hash,
                    balance_after=balance_after, is_auto_categorized=is_auto_categorized,
                    needs_review=needs_review,
                )
        except IntegrityError as exc:
            existing = Transaction.objects.filter(user=user, sms_hash=sms_hash).first()
            if existing:
                raise DuplicateTransactionError(existing) from exc
            raise

        locked_wallet.balance += _signed_delta(transaction_type, amount, sign=1)
        locked_wallet.save(update_fields=['balance', 'updated_at'])

        return txn


def reverse_transaction(txn):
    """Tranzaksiyaning hamyon balansiga ta'sirini bekor qiladi (o'chirishdan oldin chaqiriladi)."""
    with transaction.atomic():
        locked_wallet = Wallet.objects.select_for_update().get(pk=txn.wallet_id)
        locked_wallet.balance += _signed_delta(txn.transaction_type, txn.amount, sign=-1)
        locked_wallet.save(update_fields=['balance', 'updated_at'])
