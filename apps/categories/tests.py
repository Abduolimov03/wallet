from django.db import IntegrityError, transaction
from django.test import TestCase

from .models import Category


class SystemCategoryUniquenessTests(TestCase):
    """Regressiya: standart SQL unique constraint har bir NULL'ni alohida hisoblagani
    uchun, ikkita bir xil nomli tizim (user=NULL) kategoriyasi to'sqinliksiz yaratilardi."""

    def test_duplicate_system_category_is_blocked(self):
        Category.objects.create(user=None, name='Sinov kategoriyasi', category_type=Category.CategoryType.EXPENSE)
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Category.objects.create(
                    user=None, name='Sinov kategoriyasi', category_type=Category.CategoryType.EXPENSE,
                )

    def test_different_users_can_have_same_category_name(self):
        from apps.accounts.models import User

        user_a = User.objects.create_user(phone_number='+998901000001')
        user_b = User.objects.create_user(phone_number='+998901000002')
        Category.objects.create(user=user_a, name='Shaxsiy', category_type=Category.CategoryType.EXPENSE)
        # Boshqa foydalanuvchi xuddi shu nomda o'z kategoriyasini yaratishi bloklanmasligi kerak
        Category.objects.create(user=user_b, name='Shaxsiy', category_type=Category.CategoryType.EXPENSE)
        self.assertEqual(Category.objects.filter(name='Shaxsiy').count(), 2)
