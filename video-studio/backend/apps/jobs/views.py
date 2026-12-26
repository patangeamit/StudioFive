from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView
from .models import GenerationJob
from .serializers import GenerationJobSerializer


class JobDetailView(APIView):
    def get(self, request, pk):
        try:
            job = GenerationJob.objects.get(pk=pk)
        except GenerationJob.DoesNotExist:
            return Response(
                {"error": {"status": 404, "message": "Job not found."}},
                status=status.HTTP_404_NOT_FOUND,
            )
        return Response(GenerationJobSerializer(job).data)


class JobCancelView(APIView):
    def post(self, request, pk):
        try:
            job = GenerationJob.objects.get(pk=pk)
        except GenerationJob.DoesNotExist:
            return Response(
                {"error": {"status": 404, "message": "Job not found."}},
                status=status.HTTP_404_NOT_FOUND,
            )
        if job.status in {GenerationJob.Status.COMPLETED, GenerationJob.Status.CANCELLED}:
            return Response(
                {"error": {"status": 409, "message": f"Cannot cancel job in '{job.status}' state."}},
                status=status.HTTP_409_CONFLICT,
            )
        job.status = GenerationJob.Status.CANCELLED
        job.save(update_fields=["status"])
        return Response(GenerationJobSerializer(job).data)


class JobRetryView(APIView):
    def post(self, request, pk):
        try:
            job = GenerationJob.objects.get(pk=pk)
        except GenerationJob.DoesNotExist:
            return Response(
                {"error": {"status": 404, "message": "Job not found."}},
                status=status.HTTP_404_NOT_FOUND,
            )
        if job.status not in {GenerationJob.Status.FAILED, GenerationJob.Status.CANCELLED}:
            return Response(
                {"error": {"status": 409, "message": "Only failed or cancelled jobs can be retried."}},
                status=status.HTTP_409_CONFLICT,
            )
        job.status = GenerationJob.Status.PENDING
        job.progress = 0
        job.error_message = ""
        job.started_at = None
        job.completed_at = None
        job.save(update_fields=["status", "progress", "error_message", "started_at", "completed_at"])
        return Response(GenerationJobSerializer(job).data)
