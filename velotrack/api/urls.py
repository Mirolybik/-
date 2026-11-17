from django.urls import path

from . import views

app_name = "api"

urlpatterns = [
    path("", views.IndexAPIView.as_view(), name="index"),
    path("health/", views.HealthAPIView.as_view(), name="health"),
    path("schema/", views.SchemaAPIView.as_view(), name="schema"),
    path("docs/", views.DocsAPIView.as_view(), name="docs"),
    path(
        "routes/",
        views.RouteCollectionAPIView.as_view(),
        name="routes",
    ),
    path(
        "routes/<int:pk>/",
        views.RouteDetailAPIView.as_view(),
        name="route_detail",
    ),
    path(
        "rides/",
        views.RideCollectionAPIView.as_view(),
        name="rides",
    ),
    path(
        "rides/<int:pk>/",
        views.RideDetailAPIView.as_view(),
        name="ride_detail",
    ),
    path(
        "results/",
        views.ResultCollectionAPIView.as_view(),
        name="results",
    ),
    path(
        "results/<int:pk>/",
        views.ResultDetailAPIView.as_view(),
        name="result_detail",
    ),
    path("best/", views.BestAPIView.as_view(), name="best"),
]
