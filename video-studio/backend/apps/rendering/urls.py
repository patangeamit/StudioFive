from django.urls import path
from .views import (
    ProjectExportMediaView,
    ProjectExportStatusView,
    ProjectGenerateAllAudioView,
    ProjectPreviewAllView,
    ProjectRenderExportView,
    SceneAudioStreamView,
    SceneGenerateAudioView,
    SceneMediaView,
    ScenePreviewAudioView,
    ScenePreviewRenderView,
    TTSPlaygroundView,
    TTSProviderRuntimeStatusView,
    TTSProviderSpeakersView,
    TTSProviderUnloadView,
    TemplateDetailView,
    TemplateListView,
    TemplatePlaygroundPreviewView,
    ThemeListView,
)

urlpatterns = [
    path("templates/", TemplateListView.as_view(), name="template-list"),
    path("templates/<str:template_id>/", TemplateDetailView.as_view(), name="template-detail"),
    path(
        "templates/<str:template_id>/preview/",
        TemplatePlaygroundPreviewView.as_view(),
        name="template-playground-preview",
    ),
    path("themes/", ThemeListView.as_view(), name="theme-list"),
    path("scenes/<uuid:pk>/preview/", ScenePreviewRenderView.as_view(), name="scene-preview"),
    path(
        "scenes/<uuid:pk>/generate-audio/",
        SceneGenerateAudioView.as_view(),
        name="scene-generate-audio",
    ),
    path("scenes/<uuid:pk>/audio/", SceneAudioStreamView.as_view(), name="scene-audio"),
    path(
        "scenes/<uuid:pk>/preview-audio/",
        ScenePreviewAudioView.as_view(),
        name="scene-preview-audio",
    ),
    path(
        "scenes/<uuid:pk>/media/<str:kind>/",
        SceneMediaView.as_view(),
        name="scene-media",
    ),
    path(
        "projects/<uuid:pk>/preview-all/",
        ProjectPreviewAllView.as_view(),
        name="project-preview-all",
    ),
    path(
        "projects/<uuid:pk>/generate-all-audio/",
        ProjectGenerateAllAudioView.as_view(),
        name="project-generate-all-audio",
    ),
    path(
        "tts/playground/",
        TTSPlaygroundView.as_view(),
        name="tts-playground",
    ),
    path(
        "tts/providers/<str:provider_id>/speakers/",
        TTSProviderSpeakersView.as_view(),
        name="tts-provider-speakers",
    ),
    path(
        "tts/providers/<str:provider_id>/runtime/",
        TTSProviderRuntimeStatusView.as_view(),
        name="tts-provider-runtime",
    ),
    path(
        "tts/providers/<str:provider_id>/unload/",
        TTSProviderUnloadView.as_view(),
        name="tts-provider-unload",
    ),
    path(
        "projects/<uuid:pk>/render/",
        ProjectRenderExportView.as_view(),
        name="project-render-export",
    ),
    path(
        "projects/<uuid:pk>/export/",
        ProjectExportStatusView.as_view(),
        name="project-export-status",
    ),
    path(
        "projects/<uuid:pk>/export/media/",
        ProjectExportMediaView.as_view(),
        name="project-export-media",
    ),
]
