from django.urls import path

from . import views

app_name = "velotrack"

urlpatterns = [
    path("", views.index, name="index"),
    path("routes/", views.routes_list, name="routes"),
    path("routes/<int:route_id>/", views.route_detail, name="route_detail"),
    path("rides/", views.rides_list, name="rides"),
    path("best/", views.best_result, name="best"),
]
