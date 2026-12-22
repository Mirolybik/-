"""Представления регистрации и профиля пользователя."""

from django.contrib.auth.mixins import LoginRequiredMixin
from django.urls import reverse_lazy
from django.views.generic import CreateView, TemplateView, UpdateView

from .forms import CustomUserCreationForm, UserProfileForm
from .models import User


class RegisterView(CreateView):
    """Самостоятельная регистрация нового пользователя."""

    form_class = CustomUserCreationForm
    template_name = "registration/register.html"
    success_url = reverse_lazy("users:register_done")


class RegisterDoneView(TemplateView):
    """Страница подтверждения регистрации."""

    template_name = "registration/register_done.html"


class ProfileUpdateView(LoginRequiredMixin, UpdateView):
    """Просмотр и редактирование профиля текущего пользователя."""

    model = User
    form_class = UserProfileForm
    template_name = "registration/profile.html"
    success_url = reverse_lazy("users:profile")

    def get_object(self, queryset=None):
        return self.request.user
