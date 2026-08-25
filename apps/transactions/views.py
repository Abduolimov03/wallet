import hashlib

from django.utils import timezone
from drf_spectacular.utils import OpenApiParameter, extend_schema, inline_serializer
from rest_framework import serializers, status, viewsets
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.wallets.models import Wallet

from .models import Transaction
from .serializers import SMSAutoParseInputSerializer, TransactionSerializer
from .services import categorizer, sms_parser
from .services.wallet_ledger import DuplicateTransactionError, record_transaction, reverse_transaction

FILTERSET_FIELDS = ['wallet', 'category', 'transaction_type', 'source', 'needs_review']


class TransactionViewSet(viewsets.ModelViewSet):
    serializer_class = TransactionSerializer
    filterset_fields = FILTERSET_FIELDS

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):
            return Transaction.objects.none()
        return (
            Transaction.objects.filter(user=self.request.user)
            .select_related('wallet', 'category')
            .order_by('-occurred_at')
        )

    def perform_destroy(self, instance):
        reverse_transaction(instance)
        instance.delete()


def _compute_sms_hash(user_id, raw_text):
    payload = f"{user_id}:{raw_text.strip()}".encode('utf-8')
    return hashlib.sha256(payload).hexdigest()


def _resolve_wallet(user, wallet_id, parsed):
    if wallet_id:
        return Wallet.objects.filter(user=user, id=wallet_id).first()

    if parsed.card_last_four:
        wallet = Wallet.objects.filter(
            user=user, card_last_four=parsed.card_last_four, is_active=True,
        ).first()
        if wallet:
            return wallet

    if parsed.provider in (Wallet.WalletType.CLICK, Wallet.WalletType.PAYME):
        wallet = Wallet.objects.filter(user=user, wallet_type=parsed.provider, is_active=True).first()
        if wallet:
            return wallet
        # Fon jarayonida foydalanuvchidan so'ramasdan, mos hamyonni avtomatik yaratamiz.
        # get_or_create — bir vaqtda kelgan ikkita auto-parse so'rovi bir xil provayder uchun
        # ikkita alohida hamyon yaratib qo'yishining oldini oladi.
        wallet, _ = Wallet.objects.get_or_create(
            user=user, wallet_type=parsed.provider, is_active=True,
            defaults={'name': 'Click hamyon' if parsed.provider == Wallet.WalletType.CLICK else 'Payme hamyon'},
        )
        return wallet

    return Wallet.objects.filter(user=user, is_default=True, is_active=True).first()


class AutoParseTransactionView(APIView):
    throttle_scope = 'auto_parse'

    @extend_schema(
        request=SMSAutoParseInputSerializer,
        parameters=[
            OpenApiParameter(
                name='preview', type=bool, location=OpenApiParameter.QUERY, required=False,
                description="true bo'lsa, hech narsa saqlamasdan faqat tahlil natijasini qaytaradi.",
            ),
        ],
        responses={
            201: inline_serializer('AutoParseCreatedResponse', fields={
                'status': serializers.ChoiceField(choices=['created']),
                'transaction': TransactionSerializer(),
                'parsed': serializers.DictField(),
            }),
            200: inline_serializer('AutoParseDuplicateOrPreviewResponse', fields={
                'status': serializers.ChoiceField(choices=['duplicate', 'preview']),
                'transaction': TransactionSerializer(required=False),
                'parsed': serializers.DictField(required=False),
            }),
            400: inline_serializer('AutoParseWalletNotFoundResponse', fields={
                'status': serializers.ChoiceField(choices=['wallet_not_found']),
                'detail': serializers.CharField(),
                'parsed': serializers.DictField(required=False),
            }),
            422: inline_serializer('AutoParseUnparsedResponse', fields={
                'status': serializers.ChoiceField(choices=['unparsed']),
                'detail': serializers.CharField(),
            }),
            500: inline_serializer('AutoParseErrorResponse', fields={
                'status': serializers.ChoiceField(choices=['error']),
                'detail': serializers.CharField(),
            }),
        },
    )
    def post(self, request):
        input_serializer = SMSAutoParseInputSerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)
        data = input_serializer.validated_data

        raw_text = data['raw_text']
        sender = data.get('sender', '')
        occurred_at = data.get('received_at') or timezone.now()
        preview = str(request.query_params.get('preview', '')).lower() in ('1', 'true', 'yes')

        sms_hash = _compute_sms_hash(request.user.id, raw_text)
        if not preview:
            existing = Transaction.objects.filter(user=request.user, sms_hash=sms_hash).first()
            if existing:
                return Response(
                    {'status': 'duplicate', 'transaction': TransactionSerializer(existing, context={'request': request}).data},
                    status=status.HTTP_200_OK,
                )

        parsed = sms_parser.parse_sms(raw_text, sender)
        if parsed is None:
            return Response(
                {'status': 'unparsed', 'detail': "SMS matnidan summani aniqlab bo'lmadi."},
                status=status.HTTP_422_UNPROCESSABLE_ENTITY,
            )

        category, is_category_confident = categorizer.categorize(
            parsed.merchant_name, parsed.transaction_type, user=request.user,
        )
        if category is None:
            return Response(
                {'status': 'error', 'detail': "Tizim kategoriyalari topilmadi. 'python manage.py seed_categories' ni ishga tushiring."},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )
        needs_review = not (parsed.is_merchant_confident and is_category_confident)

        parsed_meta = {
            'provider': parsed.provider,
            'transaction_type': parsed.transaction_type,
            'amount': str(parsed.amount),
            'merchant_name': parsed.merchant_name,
            'card_last_four': parsed.card_last_four,
            'balance_after': str(parsed.balance_after) if parsed.balance_after is not None else None,
            'is_merchant_confident': parsed.is_merchant_confident,
            'is_category_confident': is_category_confident,
            'suggested_category': category.name,
        }

        if preview:
            return Response({'status': 'preview', 'parsed': parsed_meta}, status=status.HTTP_200_OK)

        wallet = _resolve_wallet(request.user, data.get('wallet_id'), parsed)
        if wallet is None:
            return Response(
                {
                    'status': 'wallet_not_found',
                    'detail': "Mos hamyon topilmadi. 'wallet_id' yuboring yoki avval hamyon yarating.",
                    'parsed': parsed_meta,
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        source_map = {
            'click': Transaction.Source.AUTO_CLICK,
            'payme': Transaction.Source.AUTO_PAYME,
        }
        source = source_map.get(parsed.provider, Transaction.Source.AUTO_OTHER)

        try:
            txn = record_transaction(
                user=request.user,
                wallet=wallet,
                category=category,
                transaction_type=parsed.transaction_type,
                amount=parsed.amount,
                occurred_at=occurred_at,
                source=source,
                merchant_name=parsed.merchant_name,
                raw_sms_text=raw_text,
                sms_hash=sms_hash,
                balance_after=parsed.balance_after,
                is_auto_categorized=True,
                needs_review=needs_review,
            )
        except DuplicateTransactionError as exc:
            return Response(
                {'status': 'duplicate', 'transaction': TransactionSerializer(exc.existing_transaction, context={'request': request}).data},
                status=status.HTTP_200_OK,
            )

        return Response(
            {
                'status': 'created',
                'transaction': TransactionSerializer(txn, context={'request': request}).data,
                'parsed': parsed_meta,
            },
            status=status.HTTP_201_CREATED,
        )
