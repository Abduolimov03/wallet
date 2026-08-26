from django.contrib import admin

from .models import Transaction
from .services.wallet_ledger import reverse_transaction


@admin.register(Transaction)
class TransactionAdmin(admin.ModelAdmin):
    list_display = ['occurred_at', 'user', 'transaction_type', 'amount', 'currency', 'merchant_name', 'category', 'wallet', 'source', 'needs_review']
    list_filter = ['transaction_type', 'source', 'needs_review', 'currency']
    search_fields = ['merchant_name', 'description', 'raw_sms_text', 'user__phone_number']
    autocomplete_fields = ['user', 'wallet', 'category']
    # amount/wallet/transaction_type ledger balansini belgilaydi — to'g'ridan-to'g'ri tahrirlash
    # apps/transactions/services/wallet_ledger.py'ni chetlab o'tib, balansni buzadi.
    readonly_fields = ['id', 'amount', 'wallet', 'transaction_type', 'sms_hash', 'created_at', 'updated_at']
    date_hierarchy = 'occurred_at'

    def delete_model(self, request, obj):
        reverse_transaction(obj)
        super().delete_model(request, obj)

    def delete_queryset(self, request, queryset):
        for obj in queryset:
            reverse_transaction(obj)
        super().delete_queryset(request, queryset)
