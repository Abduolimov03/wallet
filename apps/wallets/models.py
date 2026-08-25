import uuid

from django.conf import settings
from django.db import models


class Wallet(models.Model):
    class WalletType(models.TextChoices):
        CASH = 'cash', 'Naqd pul'
        CARD = 'card', 'Uzcard/Humo'
        CLICK = 'click', 'Click hamyon'
        PAYME = 'payme', 'Payme hamyon'
        BANK = 'bank', 'Bank hisobi'
        OTHER = 'other', 'Boshqa'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='wallets')
    name = models.CharField(max_length=100)
    wallet_type = models.CharField(max_length=10, choices=WalletType.choices, default=WalletType.CASH)
    card_last_four = models.CharField(
        max_length=4, blank=True, null=True,
        help_text="Kartaning oxirgi 4 raqami — kiruvchi SMS'dagi *1234 bilan avtomatik moslashtirish uchun.",
    )
    balance = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    currency = models.CharField(max_length=3, default='UZS')
    color = models.CharField(max_length=7, default='#4C6FFF')
    icon = models.CharField(max_length=50, default='wallet')
    is_default = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'wallets'
        verbose_name = 'Hamyon'
        verbose_name_plural = 'Hamyonlar'
        indexes = [
            models.Index(fields=['user', 'is_active']),
            models.Index(fields=['user', 'wallet_type']),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=['user', 'card_last_four'],
                name='uniq_user_card_last_four',
                condition=models.Q(card_last_four__isnull=False),
            ),
        ]

    def __str__(self):
        return f"{self.name} ({self.get_wallet_type_display()})"
