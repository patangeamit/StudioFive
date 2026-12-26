from django.urls import path
from .views import ProjectDetailView, ProjectJobsListView, ProjectListCreateView

urlpatterns = [
    path("projects/", ProjectListCreateView.as_view(), name="project-list-create"),
    path("projects/<uuid:pk>/", ProjectDetailView.as_view(), name="project-detail"),
    path("projects/<uuid:pk>/jobs/", ProjectJobsListView.as_view(), name="project-jobs"),
]
