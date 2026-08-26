from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import AutoParseTransactionView, TransactionViewSet

router = DefaultRouter()
router.register('', TransactionViewSet, basename='transaction')

urlpatterns = [
    # DIQQAT: bu yo'l router'dan OLDIN turishi shart, aks holda "auto-parse"
    # router'ning <pk>/ qoliplariga to'g'ri kelib, 405 xato beradi.
    path('auto-parse/', AutoParseTransactionView.as_view(), name='transaction-auto-parse'),
] + router.urls
