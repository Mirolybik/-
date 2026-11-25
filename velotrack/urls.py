from django.urls import path

from . import views

app_name = "velotrack"

urlpatterns = [
    path("", views.IndexView.as_view(), name="index"),
    path("routes/", views.RouteListView.as_view(), name="routes"),
    path(
        "routes/<int:route_id>/",
        views.RouteDetailView.as_view(),
        name="route_detail_by_id",
    ),
    path(
        "routes/<slug:slug>/",
        views.RouteDetailView.as_view(),
        name="route_detail",
    ),
    path("rides/", views.RideListView.as_view(), name="rides"),
    path("best/", views.BestResultView.as_view(), name="best"),
]
