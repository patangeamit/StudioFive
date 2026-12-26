from django.urls import include, path

urlpatterns = [
    path("api/", include("apps.projects.urls")),
    path("api/", include("apps.scripts.urls")),
    path("api/", include("apps.storyboards.urls")),
    path("api/", include("apps.jobs.urls")),
    path("api/", include("apps.providers.urls")),
    path("api/", include("apps.rendering.urls")),
]
