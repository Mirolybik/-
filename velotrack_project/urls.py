"""URL configuration for velotrack_project project.

Маршруты веб-части проекта VeloTrack вынесены в приложение ``velotrack``
и подключены под собственным пространством имён ``velotrack``.
REST API подключено под префиксом ``/api/v1/``.
"""
from django.conf import settings
from django.contrib import admin
from django.urls import include, path

from velotrack.views import HealthView

urlpatterns = [
    path('admin/', admin.site.urls),
    path('accounts/', include('django.contrib.auth.urls')),
    path('health/', HealthView.as_view(), name='health'),
    path('api/v1/', include('velotrack.api.urls')),
    path('', include('velotrack.urls')),
]

if getattr(settings, "DEBUG_TOOLBAR_ENABLED", False):
    urlpatterns += [path("__debug__/", include("debug_toolbar.urls"))]
