import uuid

from django.conf import settings
from django.db import models


class Category(models.Model):
    class CategoryType(models.TextChoices):
        EXPENSE = 'expense', 'Xarajat'
        INCOME = 'income', 'Daromad'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        related_name='categories', null=True, blank=True,
        help_text="Bo'sh bo'lsa — tizim (default) kategoriyasi, barcha foydalanuvchilarga ko'rinadi.",
    )
    name = models.CharField(max_length=100)
    category_type = models.CharField(max_length=10, choices=CategoryType.choices, default=CategoryType.EXPENSE)
    icon = models.CharField(max_length=50, default='shopping-bag')
    color = models.CharField(max_length=7, default='#8A8A8E')
    is_system = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'categories'
        verbose_name = 'Kategoriya'
        verbose_name_plural = 'Kategoriyalar'
        constraints = [
            # nulls_distinct=False: user=NULL (tizim kategoriyalari) uchun ham nom+tur takrorlanmasligi
            # standart SQL xatti-harakati (NULL != NULL) bo'yicha emas, haqiqatda ta'minlanadi.
            models.UniqueConstraint(
                fields=['user', 'name', 'category_type'], name='uniq_user_category_name', nulls_distinct=False,
            ),
        ]
        indexes = [models.Index(fields=['user', 'category_type'])]

    def __str__(self):
        return self.name


class MerchantCategoryRule(models.Model):
    """Brend/kalit so'z -> kategoriya moslashtirish qoidasi (admin panelda boshqariladi)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    keyword = models.CharField(
        max_length=100, unique=True, db_index=True,
        help_text="Katta harflarga o'girib solishtiriladi, masalan: EVOS, YANDEX, KORZINKA.",
    )
    category = models.ForeignKey(Category, on_delete=models.CASCADE, related_name='merchant_rules')
    priority = models.PositiveSmallIntegerField(default=0, help_text="Katta raqam — yuqori ustuvorlik.")
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = 'merchant_category_rules'
        verbose_name = "Brend -> Kategoriya qoidasi"
        verbose_name_plural = "Brend -> Kategoriya qoidalari"
        ordering = ['-priority', 'keyword']

    def __str__(self):
        return f"{self.keyword} -> {self.category.name}"

    def save(self, *args, **kwargs):
        self.keyword = self.keyword.strip().upper()
        super().save(*args, **kwargs)
