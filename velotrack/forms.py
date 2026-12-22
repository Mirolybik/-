"""Формы веб-части VeloTrack."""

from django import forms
from django.utils import timezone

from .models import Ride, Route


class RideForm(forms.ModelForm):
    """Создание и редактирование поездки."""

    class Meta:
        model = Ride
        fields = ("route", "rider", "date", "duration_min")
        labels = {
            "route": "Маршрут",
            "rider": "Райдер",
            "date": "Дата поездки",
            "duration_min": "Длительность, мин",
        }
        widgets = {
            "date": forms.DateInput(attrs={"type": "date"}),
            "duration_min": forms.NumberInput(attrs={"min": 1}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["route"].queryset = Route.objects.order_by("title")

    def clean_date(self):
        day = self.cleaned_data["date"]
        if day < timezone.localdate():
            raise forms.ValidationError(
                "Дата поездки не может быть в прошлом."
            )
        return day
