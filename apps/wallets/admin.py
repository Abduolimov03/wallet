from django.contrib import admin

from .models import Wallet


@admin.register(Wallet)
class WalletAdmin(admin.ModelAdmin):
    list_display = ['name', 'user', 'wallet_type', 'card_last_four', 'balance', 'currency', 'is_active']
    list_filter = ['wallet_type', 'is_active', 'currency']
    search_fields = ['name', 'user__phone_number', 'card_last_four']
    autocomplete_fields = ['user']
    # balance faqat apps/transactions/services/wallet_ledger.py orqali o'zgarishi kerak —
    # to'g'ridan-to'g'ri admin'dan tahrirlash tranzaksiya tarixisiz balansni o'zgartirib qo'yadi.
    readonly_fields = ['balance']
