from django.urls import path
from .views import JobCancelView, JobDetailView, JobRetryView

urlpatterns = [
    path("jobs/<uuid:pk>/", JobDetailView.as_view(), name="job-detail"),
    path("jobs/<uuid:pk>/cancel/", JobCancelView.as_view(), name="job-cancel"),
    path("jobs/<uuid:pk>/retry/", JobRetryView.as_view(), name="job-retry"),
]
