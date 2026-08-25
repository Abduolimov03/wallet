import secrets

from django.conf import settings
from django.utils import timezone
from django.utils.module_loading import import_string
from drf_spectacular.utils import extend_schema, inline_serializer
from rest_framework import generics, permissions, serializers, status
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken

from .models import PhoneOTP, User
from .serializers import RequestOTPSerializer, UserSerializer, VerifyOTPSerializer


def _generate_code():
    return ''.join(secrets.choice('0123456789') for _ in range(settings.OTP_CODE_LENGTH))


def _issue_tokens(user):
    refresh = RefreshToken.for_user(user)
    return {'access': str(refresh.access_token), 'refresh': str(refresh)}


class RequestOTPView(APIView):
    permission_classes = [permissions.AllowAny]
    throttle_scope = 'otp_request'

    @extend_schema(
        request=RequestOTPSerializer,
        responses={200: inline_serializer('RequestOTPResponse', fields={
            'detail': serializers.CharField(),
            'expires_in': serializers.IntegerField(),
            'debug_code': serializers.CharField(required=False, help_text="Faqat DEBUG=True bo'lganda qaytadi."),
        })},
    )
    def post(self, request):
        serializer = RequestOTPSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        phone_number = serializer.validated_data['phone_number']

        code = _generate_code()
        otp = PhoneOTP(
            phone_number=phone_number,
            expires_at=timezone.now() + timezone.timedelta(seconds=settings.OTP_TTL_SECONDS),
        )
        otp.set_code(code)
        otp.save()

        backend_class = import_string(settings.SMS_PROVIDER_BACKEND)
        backend_class().send(phone_number, f"Sizning tasdiqlash kodingiz: {code}")

        payload = {'detail': "Tasdiqlash kodi yuborildi.", 'expires_in': settings.OTP_TTL_SECONDS}
        if settings.DEBUG:
            payload['debug_code'] = code  # faqat DEBUG=True bo'lganda, testlash uchun
        return Response(payload, status=status.HTTP_200_OK)


class VerifyOTPView(APIView):
    permission_classes = [permissions.AllowAny]
    throttle_scope = 'otp_verify'

    @extend_schema(
        request=VerifyOTPSerializer,
        responses={200: inline_serializer('VerifyOTPResponse', fields={
            'access': serializers.CharField(),
            'refresh': serializers.CharField(),
            'is_new_user': serializers.BooleanField(),
            'user': UserSerializer(),
        })},
    )
    def post(self, request):
        serializer = VerifyOTPSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        phone_number = serializer.validated_data['phone_number']
        code = serializer.validated_data['code']

        otp = (
            PhoneOTP.objects.filter(phone_number=phone_number, is_used=False)
            .order_by('-created_at')
            .first()
        )
        if otp is None or otp.is_expired:
            return Response({'detail': "Kod eskirgan yoki topilmadi. Qaytadan so'rang."}, status=status.HTTP_400_BAD_REQUEST)
        if otp.attempts >= settings.OTP_MAX_ATTEMPTS:
            return Response({'detail': "Urinishlar soni tugadi. Yangi kod so'rang."}, status=status.HTTP_429_TOO_MANY_REQUESTS)

        if not otp.check_code(code):
            otp.attempts += 1
            otp.save(update_fields=['attempts'])
            remaining = settings.OTP_MAX_ATTEMPTS - otp.attempts
            return Response({'detail': "Kod noto'g'ri.", 'remaining_attempts': remaining}, status=status.HTTP_400_BAD_REQUEST)

        otp.is_used = True
        otp.save(update_fields=['is_used'])

        user, created = User.objects.get_or_create(phone_number=phone_number)
        if not user.is_phone_verified:
            user.is_phone_verified = True
            user.save(update_fields=['is_phone_verified'])

        tokens = _issue_tokens(user)
        return Response(
            {**tokens, 'is_new_user': created, 'user': UserSerializer(user).data},
            status=status.HTTP_200_OK,
        )


class MeView(generics.RetrieveUpdateAPIView):
    serializer_class = UserSerializer

    def get_object(self):
        return self.request.user
