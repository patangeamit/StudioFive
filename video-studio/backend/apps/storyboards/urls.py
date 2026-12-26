from django.urls import path
from .views import (
    ProjectApproveStoryboardView,
    ProjectGenerateStoryboardView,
    ProjectManualStoryboardImportView,
    ProjectManualStoryboardPromptView,
    ProjectSceneCreateView,
    ProjectStoryboardView,
    SceneDetailView,
    SceneDuplicateView,
)

urlpatterns = [
    path(
        "projects/<uuid:pk>/storyboard/",
        ProjectStoryboardView.as_view(),
        name="project-storyboard",
    ),
    path(
        "projects/<uuid:pk>/scenes/",
        ProjectSceneCreateView.as_view(),
        name="project-scene-create",
    ),
    path(
        "projects/<uuid:pk>/generate-storyboard/",
        ProjectGenerateStoryboardView.as_view(),
        name="project-generate-storyboard",
    ),
    path(
        "projects/<uuid:pk>/storyboard/manual-prompt/",
        ProjectManualStoryboardPromptView.as_view(),
        name="project-storyboard-manual-prompt",
    ),
    path(
        "projects/<uuid:pk>/storyboard/manual-import/",
        ProjectManualStoryboardImportView.as_view(),
        name="project-storyboard-manual-import",
    ),
    path(
        "projects/<uuid:pk>/approve-storyboard/",
        ProjectApproveStoryboardView.as_view(),
        name="project-approve-storyboard",
    ),
    path("scenes/<uuid:pk>/", SceneDetailView.as_view(), name="scene-detail"),
    path("scenes/<uuid:pk>/duplicate/", SceneDuplicateView.as_view(), name="scene-duplicate"),
]
