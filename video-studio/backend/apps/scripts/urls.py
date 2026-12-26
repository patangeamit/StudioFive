from django.urls import path
from .views import (
    ProjectApproveScriptView,
    ProjectGenerateScriptView,
    ProjectManualScriptImportView,
    ProjectManualScriptPromptView,
    ProjectScriptView,
)

urlpatterns = [
    path("projects/<uuid:pk>/script/", ProjectScriptView.as_view(), name="project-script"),
    path(
        "projects/<uuid:pk>/script/manual-prompt/",
        ProjectManualScriptPromptView.as_view(),
        name="project-script-manual-prompt",
    ),
    path(
        "projects/<uuid:pk>/script/manual-import/",
        ProjectManualScriptImportView.as_view(),
        name="project-script-manual-import",
    ),
    path(
        "projects/<uuid:pk>/generate-script/",
        ProjectGenerateScriptView.as_view(),
        name="project-generate-script",
    ),
    path(
        "projects/<uuid:pk>/approve-script/",
        ProjectApproveScriptView.as_view(),
        name="project-approve-script",
    ),
]
