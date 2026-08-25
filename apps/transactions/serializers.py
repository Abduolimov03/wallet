from django.db.models import Q
from rest_framework import serializers

from apps.categories.models import Category
from apps.categories.serializers import CategorySerializer
from apps.wallets.models import Wallet
from apps.wallets.serializers import WalletSerializer

from .models import Transaction


class TransactionSerializer(serializers.ModelSerializer):
    wallet_detail = WalletSerializer(source='wallet', read_only=True)
    category_detail = CategorySerializer(source='category', read_only=True)

    class Meta:
        model = Transaction
        fields = [
            'id', 'wallet', 'wallet_detail', 'category', 'category_detail',
            'transaction_type', 'amount', 'currency', 'merchant_name', 'description',
            'occurred_at', 'source', 'is_auto_categorized', 'needs_review', 'created_at',
        ]
        read_only_fields = ['id', 'currency', 'source', 'is_auto_categorized', 'needs_review', 'created_at']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        request = self.context.get('request')
        if request is not None and request.user.is_authenticated:
            self.fields['wallet'].queryset = Wallet.objects.filter(user=request.user)
            self.fields['category'].queryset = Category.objects.filter(
                Q(user=request.user) | Q(user__isnull=True)
            )

    def validate_amount(self, value):
        if value <= 0:
            raise serializers.ValidationError("Summa musbat bo'lishi kerak.")
        return value

    def validate(self, attrs):
        if self.instance is not None:
            # Ledger yaxlitligi uchun: summa/hamyon/tur yangilashda o'zgartirilishi mumkin emas
            for locked_field in ('amount', 'wallet', 'transaction_type'):
                if locked_field in attrs and attrs[locked_field] != getattr(self.instance, locked_field):
                    raise serializers.ValidationError({
                        locked_field: "Bu maydonni tahrirlab bo'lmaydi. Tranzaksiyani o'chirib, qaytadan kiriting.",
                    })
        return attrs

    def create(self, validated_data):
        from .services.wallet_ledger import record_transaction

        request = self.context['request']
        return record_transaction(
            user=request.user,
            wallet=validated_data['wallet'],
            category=validated_data['category'],
            transaction_type=validated_data['transaction_type'],
            amount=validated_data['amount'],
            merchant_name=validated_data.get('merchant_name', ''),
            description=validated_data.get('description', ''),
            occurred_at=validated_data['occurred_at'],
            source=Transaction.Source.MANUAL,
        )

    def update(self, instance, validated_data):
        if 'category' in validated_data and validated_data['category'] != instance.category:
            instance.is_auto_categorized = False
            instance.needs_review = False
        return super().update(instance, validated_data)


class SMSAutoParseInputSerializer(serializers.Serializer):
    raw_text = serializers.CharField(allow_blank=False, max_length=2000)
    sender = serializers.CharField(required=False, allow_blank=True, max_length=30, default='')
    received_at = serializers.DateTimeField(required=False)
    wallet_id = serializers.UUIDField(required=False)
