from django.contrib import admin

from .models import Category, MerchantCategoryRule


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ['name', 'category_type', 'user', 'is_system']
    list_filter = ['category_type', 'is_system']
    search_fields = ['name', 'user__phone_number']
    autocomplete_fields = ['user']


@admin.register(MerchantCategoryRule)
class MerchantCategoryRuleAdmin(admin.ModelAdmin):
    list_display = ['keyword', 'category', 'priority', 'is_active']
    list_filter = ['is_active', 'category']
    search_fields = ['keyword']
    autocomplete_fields = ['category']
    ordering = ['-priority', 'keyword']
