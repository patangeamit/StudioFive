from django.urls import path
from .views import HealthView, ProvidersListView, SettingsView, TestLLMConnectionView

urlpatterns = [
    path("health/", HealthView.as_view(), name="health"),
    path("providers/", ProvidersListView.as_view(), name="providers-list"),
    path("settings/", SettingsView.as_view(), name="settings"),
    path("settings/test-llm/", TestLLMConnectionView.as_view(), name="settings-test-llm"),
]
