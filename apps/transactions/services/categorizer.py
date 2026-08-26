"""Brend nomi asosida kategoriya aniqlash (qoidaga asoslangan, kalit so'zlar mexanizmi).

Qoidalar bazada (MerchantCategoryRule) saqlanadi, shuning uchun yangi brend qo'shish uchun
kod deploy qilish shart emas — admin panel orqali ham boshqarish mumkin. Kelajakda bu
funksiya ML-klassifikatorga almashtirilsa ham, chaqiruv interfeysi (merchant_name, user -> Category)
o'zgarmay qoladi.
"""
from apps.categories.models import Category, MerchantCategoryRule

FALLBACK_CATEGORY_NAMES = {
    Category.CategoryType.EXPENSE: 'Boshqa xarajat',
    Category.CategoryType.INCOME: 'Boshqa daromad',
}


def _fallback_category(transaction_type):
    return (
        Category.objects.filter(user__isnull=True, is_system=True, name=FALLBACK_CATEGORY_NAMES[transaction_type])
        .first()
    )


def categorize(merchant_name: str, transaction_type: str, user=None):
    """
    Berilgan brend nomiga mos kategoriyani topadi.
    Qaytaradi: (Category | None, is_confident: bool)
    """
    normalized = (merchant_name or '').strip().upper()

    if normalized:
        rules = MerchantCategoryRule.objects.filter(is_active=True).select_related('category').order_by('-priority')
        for rule in rules:
            # Faqat bitta yo'nalish: qoida kalit so'zi ajratilgan brend ichida bo'lishi kerak.
            # Teskari tekshiruv (normalized in rule.keyword) qisqa, tasodifiy bo'lak ("YA") ni
            # uzun kalit so'zga ("YANDEX") noto'g'ri mos deb hisoblardi.
            if rule.keyword in normalized and rule.category.category_type == transaction_type:
                return rule.category, True

    return _fallback_category(transaction_type), False
