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
    path(
        "my/rides/",
        views.MyRideListView.as_view(),
        name="my_rides",
    ),
    path(
        "rides/create/",
        views.RideCreateView.as_view(),
        name="ride_create",
    ),
    path(
        "rides/<int:pk>/",
        views.RideDetailView.as_view(),
        name="ride_detail",
    ),
    path(
        "rides/<int:pk>/edit/",
        views.RideUpdateView.as_view(),
        name="ride_update",
    ),
    path(
        "rides/<int:pk>/cancel/",
        views.RideCancelView.as_view(),
        name="ride_cancel",
    ),
    path("best/", views.BestResultView.as_view(), name="best"),
]
