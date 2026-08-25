from django.contrib import admin

from .models import Wallet


@admin.register(Wallet)
class WalletAdmin(admin.ModelAdmin):
    list_display = ['name', 'user', 'wallet_type', 'card_last_four', 'balance', 'currency', 'is_active']
    list_filter = ['wallet_type', 'is_active', 'currency']
    search_fields = ['name', 'user__phone_number', 'card_last_four']
    autocomplete_fields = ['user']
