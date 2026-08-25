from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

urlpatterns = [
    path('admin/', admin.site.urls),

    path('api/v1/auth/', include('apps.accounts.urls')),
    path('api/v1/wallets/', include('apps.wallets.urls')),
    path('api/v1/categories/', include('apps.categories.urls')),
    path('api/v1/transactions/', include('apps.transactions.urls')),

    path('api/schema/', SpectacularAPIView.as_view(), name='schema'),
    path('api/docs/', SpectacularSwaggerView.as_view(url_name='schema'), name='swagger-ui'),
]
