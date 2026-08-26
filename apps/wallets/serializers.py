from rest_framework import serializers

from .models import Wallet


class WalletSerializer(serializers.ModelSerializer):
    initial_balance = serializers.DecimalField(
        max_digits=14, decimal_places=2, write_only=True, required=False, default=0,
    )

    class Meta:
        model = Wallet
        fields = [
            'id', 'name', 'wallet_type', 'card_last_four', 'balance', 'initial_balance',
            'currency', 'color', 'icon', 'is_default', 'is_active', 'created_at', 'updated_at',
        ]
        read_only_fields = ['id', 'balance', 'created_at', 'updated_at']

    def create(self, validated_data):
        initial_balance = validated_data.pop('initial_balance', 0)
        validated_data['balance'] = initial_balance
        validated_data['user'] = self.context['request'].user
        return super().create(validated_data)

    def update(self, instance, validated_data):
        validated_data.pop('initial_balance', None)
        return super().update(instance, validated_data)
