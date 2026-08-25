from django.contrib import admin

from .models import Transaction


@admin.register(Transaction)
class TransactionAdmin(admin.ModelAdmin):
    list_display = ['occurred_at', 'user', 'transaction_type', 'amount', 'currency', 'merchant_name', 'category', 'wallet', 'source', 'needs_review']
    list_filter = ['transaction_type', 'source', 'needs_review', 'currency']
    search_fields = ['merchant_name', 'description', 'raw_sms_text', 'user__phone_number']
    autocomplete_fields = ['user', 'wallet', 'category']
    readonly_fields = ['id', 'sms_hash', 'created_at', 'updated_at']
    date_hierarchy = 'occurred_at'
