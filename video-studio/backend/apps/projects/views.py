import shutil
from django.db.models import Count, Q
from rest_framework import generics, status
from rest_framework.response import Response
from rest_framework.views import APIView
from apps.jobs.serializers import GenerationJobSerializer
from core.paths import PathTraversalError, resolve_storage_path
from .models import Project
from .serializers import ProjectSerializer


def _annotated_projects():
    return Project.objects.annotate(
        annotated_script_count=Count("script_sections", distinct=True),
        annotated_scene_count=Count("storyboard_scenes", distinct=True),
        annotated_active_job_count=Count(
            "jobs",
            filter=Q(jobs__status__in=["pending", "running"]),
            distinct=True,
        ),
    )


class ProjectListCreateView(generics.ListCreateAPIView):
    serializer_class = ProjectSerializer

    def get_queryset(self):
        qs = _annotated_projects()
        engine_filter = self.request.query_params.get("engine")
        if engine_filter in {"2d", "3d"}:
            qs = qs.filter(render_engine=engine_filter)
        status_filter = self.request.query_params.get("status")
        if status_filter:
            qs = qs.filter(status=status_filter)
        search = self.request.query_params.get("q")
        if search:
            qs = qs.filter(
                Q(title__icontains=search) | Q(description__icontains=search)
            )
        return qs

    def perform_create(self, serializer):
        project = serializer.save()
        try:
            project_dir = resolve_storage_path(project_id=str(project.id))
            project_dir.mkdir(parents=True, exist_ok=True)
        except PathTraversalError:
            pass


class ProjectDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = ProjectSerializer
    lookup_field = "pk"

    def get_queryset(self):
        return _annotated_projects()

    def perform_destroy(self, instance: Project) -> None:
        project_id = str(instance.id)
        instance.delete()
        try:
            project_dir = resolve_storage_path(project_id=project_id)
            if project_dir.exists():
                shutil.rmtree(project_dir)
        except (PathTraversalError, OSError):
            pass


class ProjectJobsListView(APIView):
    def get(self, request, pk):
        try:
            project = Project.objects.get(pk=pk)
        except Project.DoesNotExist:
            return Response(
                {"error": {"status": 404, "message": "Project not found."}},
                status=status.HTTP_404_NOT_FOUND,
            )

        jobs = project.jobs.all().order_by("-created_at")[:100]
        return Response(GenerationJobSerializer(jobs, many=True).data)
