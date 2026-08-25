from django.core.management.base import BaseCommand
from django.db import transaction

from apps.categories.models import Category, MerchantCategoryRule

SYSTEM_CATEGORIES = [
    {'name': 'Oziq-ovqat', 'category_type': Category.CategoryType.EXPENSE, 'icon': 'shopping-cart', 'color': '#34C759'},
    {'name': 'Kafe va restoran', 'category_type': Category.CategoryType.EXPENSE, 'icon': 'coffee', 'color': '#FF9500'},
    {'name': 'Transport', 'category_type': Category.CategoryType.EXPENSE, 'icon': 'car', 'color': '#007AFF'},
    {'name': 'Kiyim-kechak', 'category_type': Category.CategoryType.EXPENSE, 'icon': 'shirt', 'color': '#AF52DE'},
    {'name': 'Kommunal to\'lovlar', 'category_type': Category.CategoryType.EXPENSE, 'icon': 'bolt', 'color': '#FFCC00'},
    {'name': 'Aloqa va internet', 'category_type': Category.CategoryType.EXPENSE, 'icon': 'wifi', 'color': '#5AC8FA'},
    {'name': 'Sog\'liqni saqlash', 'category_type': Category.CategoryType.EXPENSE, 'icon': 'heart', 'color': '#FF3B30'},
    {'name': 'Ta\'lim', 'category_type': Category.CategoryType.EXPENSE, 'icon': 'book', 'color': '#5856D6'},
    {'name': 'Ko\'ngilochar', 'category_type': Category.CategoryType.EXPENSE, 'icon': 'film', 'color': '#FF2D55'},
    {'name': 'Uy-ro\'zg\'or', 'category_type': Category.CategoryType.EXPENSE, 'icon': 'home', 'color': '#A2845E'},
    {'name': 'Boshqa xarajat', 'category_type': Category.CategoryType.EXPENSE, 'icon': 'more-horizontal', 'color': '#8A8A8E'},
    {'name': 'Ish haqi', 'category_type': Category.CategoryType.INCOME, 'icon': 'briefcase', 'color': '#34C759'},
    {'name': 'Sovg\'a', 'category_type': Category.CategoryType.INCOME, 'icon': 'gift', 'color': '#FF9500'},
    {'name': 'Boshqa daromad', 'category_type': Category.CategoryType.INCOME, 'icon': 'trending-up', 'color': '#8A8A8E'},
]

# Brend kalit so'zi -> tizim kategoriyasi nomi. Yangi brendlar admin panel orqali ham qo'shilishi mumkin.
MERCHANT_RULES = {
    'Oziq-ovqat': ['KORZINKA', 'MAKRO', 'CARREFOUR', 'HAVAS', 'SMART BAZAR', 'GROSSMART', 'ASIA MARKET', 'OFFRO'],
    'Kafe va restoran': [
        'EVOS', 'KFC', 'MCDONALD', 'MCDONALDS', 'CHOPAR', 'CINNABON', 'STARBUCKS', 'COSTA COFFEE',
        'OQTEPA', 'CENTRAL PARK', 'BLACKSTAR', 'BLACK STAR BURGER', 'ROVSHAN',
    ],
    'Transport': ['YANDEX', 'INDRIVE', 'INDRAYV', 'BOLT', 'MYTAXI', 'EXPRESS24'],
    'Kiyim-kechak': ['LC WAIKIKI', 'LCWAIKIKI', 'ZARA', 'H&M', 'OSTIN', 'MANGO', 'COLINS', 'COTTON CLUB'],
    'Kommunal to\'lovlar': ['HUDUDGAZ', 'TOSHELEKTR', 'TERMOSTAR', 'SUVSOZ', 'ISSIQLIK'],
    'Aloqa va internet': ['BEELINE', 'UCELL', 'UMS', 'UZMOBILE', 'PERFECTUM', 'SARKOR', 'UZONLINE', 'TPS'],
    'Sog\'liqni saqlash': ['APTEKA', 'DORIXON', 'PHARM'],
    'Ko\'ngilochar': ['CINEMA', 'KINOTEATR', 'MEGAPLANET', 'IMAX'],
}


class Command(BaseCommand):
    help = "Tizim (default) kategoriyalarini va brend->kategoriya qoidalarini bazaga yozadi. Qayta ishga tushirish xavfsiz."

    @transaction.atomic
    def handle(self, *args, **options):
        categories_by_name = {}
        created_categories = 0
        for item in SYSTEM_CATEGORIES:
            category, created = Category.objects.get_or_create(
                user=None, name=item['name'], category_type=item['category_type'],
                defaults={'icon': item['icon'], 'color': item['color'], 'is_system': True},
            )
            categories_by_name[item['name']] = category
            created_categories += int(created)

        created_rules = 0
        for category_name, keywords in MERCHANT_RULES.items():
            category = categories_by_name[category_name]
            for keyword in keywords:
                _, created = MerchantCategoryRule.objects.get_or_create(
                    keyword=keyword.strip().upper(), defaults={'category': category},
                )
                created_rules += int(created)

        self.stdout.write(self.style.SUCCESS(
            f"Tayyor: {created_categories} yangi kategoriya, {created_rules} yangi brend qoidasi qo'shildi."
        ))
