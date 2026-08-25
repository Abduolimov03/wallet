from rest_framework import serializers

from .models import Category


class CategorySerializer(serializers.ModelSerializer):
    is_mine = serializers.SerializerMethodField()

    class Meta:
        model = Category
        fields = ['id', 'name', 'category_type', 'icon', 'color', 'is_system', 'is_mine', 'created_at']
        read_only_fields = ['id', 'is_system', 'created_at']

    def get_is_mine(self, obj) -> bool:
        return obj.user_id is not None

    def create(self, validated_data):
        validated_data['user'] = self.context['request'].user
        validated_data['is_system'] = False
        return super().create(validated_data)
