import uuid
from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models


class Transaction(models.Model):
    class TransactionType(models.TextChoices):
        EXPENSE = 'expense', 'Xarajat'
        INCOME = 'income', 'Daromad'

    class Source(models.TextChoices):
        MANUAL = 'manual', "Qo'lda kiritilgan"
        AUTO_CLICK = 'auto_click', 'Click (Avtomatik)'
        AUTO_PAYME = 'auto_payme', 'Payme (Avtomatik)'
        AUTO_OTHER = 'auto_other', 'Boshqa (Avtomatik)'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='transactions')
    wallet = models.ForeignKey('wallets.Wallet', on_delete=models.PROTECT, related_name='transactions')
    category = models.ForeignKey('categories.Category', on_delete=models.PROTECT, related_name='transactions')

    transaction_type = models.CharField(max_length=10, choices=TransactionType.choices)
    amount = models.DecimalField(
        max_digits=14, decimal_places=2, validators=[MinValueValidator(Decimal('0.01'))],
    )
    currency = models.CharField(max_length=3, default='UZS')
    merchant_name = models.CharField(max_length=150, blank=True)
    description = models.CharField(max_length=255, blank=True)
    occurred_at = models.DateTimeField(help_text="Tranzaksiya sodir bo'lgan vaqt (SMS'dagi yoki qo'lda kiritilgan).")

    source = models.CharField(max_length=12, choices=Source.choices, default=Source.MANUAL)
    raw_sms_text = models.TextField(blank=True)
    sms_hash = models.CharField(
        max_length=64, blank=True, null=True,
        help_text="SHA-256(user_id + xom SMS matni) — takroriy tranzaksiyalarni bloklash uchun.",
    )
    balance_after = models.DecimalField(
        max_digits=14, decimal_places=2, null=True, blank=True,
        help_text="SMS ichida ko'rsatilgan qoldiq (agar bo'lsa) — tekshiruv/audit uchun saqlanadi.",
    )

    is_auto_categorized = models.BooleanField(default=False)
    needs_review = models.BooleanField(
        default=False, help_text="Avtomatik aniqlash ishonchsiz bo'lganda True — foydalanuvchi tasdiqlashi tavsiya etiladi.",
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'transactions'
        verbose_name = 'Tranzaksiya'
        verbose_name_plural = 'Tranzaksiyalar'
        ordering = ['-occurred_at']
        indexes = [
            models.Index(fields=['user', '-occurred_at']),
            models.Index(fields=['wallet', '-occurred_at']),
            models.Index(fields=['user', 'category']),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=['user', 'sms_hash'],
                name='uniq_user_sms_hash',
                condition=models.Q(sms_hash__isnull=False),
            ),
            models.CheckConstraint(
                condition=models.Q(amount__gt=0),
                name='transaction_amount_positive',
            ),
        ]

    def __str__(self):
        return f"{self.get_transaction_type_display()} {self.amount} {self.currency} — {self.merchant_name or self.description}"
