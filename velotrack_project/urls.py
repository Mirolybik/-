"""URL configuration for velotrack_project project.

Маршруты веб-части проекта VeloTrack вынесены в приложение ``velotrack``
и подключены под собственным пространством имён ``velotrack``.
"""
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', include('velotrack.urls')),
]
