from rest_framework import serializers

from .models import User, phone_validator


class RequestOTPSerializer(serializers.Serializer):
    phone_number = serializers.CharField(validators=[phone_validator])


class VerifyOTPSerializer(serializers.Serializer):
    phone_number = serializers.CharField(validators=[phone_validator])
    code = serializers.CharField(min_length=4, max_length=6)


class LogoutSerializer(serializers.Serializer):
    refresh = serializers.CharField()


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ['id', 'phone_number', 'full_name', 'is_phone_verified', 'date_joined']
        read_only_fields = ['id', 'phone_number', 'is_phone_verified', 'date_joined']
