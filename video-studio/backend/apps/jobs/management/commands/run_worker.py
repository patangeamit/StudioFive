from __future__ import annotations

import logging
import signal
import time
from django.core.management.base import BaseCommand
from django.utils import timezone
from apps.jobs.models import GenerationJob
from apps.jobs.services import claim_next_pending_job
from apps.rendering.audio_services import execute_audio_generation_job
from apps.rendering.export_services import execute_final_export_job
from apps.rendering.services import execute_scene_preview_job
from apps.scripts.services import execute_script_generation_job
from apps.storyboards.services import execute_storyboard_generation_job

logger = logging.getLogger(__name__)


def dispatch_job(job: GenerationJob) -> None:
    if job.job_type == GenerationJob.JobType.SCRIPT_GENERATION:
        execute_script_generation_job(job)
        return
    if job.job_type == GenerationJob.JobType.STORYBOARD_GENERATION:
        execute_storyboard_generation_job(job)
        return
    if job.job_type == GenerationJob.JobType.SCENE_PREVIEW:
        execute_scene_preview_job(job)
        return
    if job.job_type == GenerationJob.JobType.AUDIO_GENERATION:
        execute_audio_generation_job(job)
        return
    if job.job_type == GenerationJob.JobType.FINAL_EXPORT:
        execute_final_export_job(job)
        return
    raise NotImplementedError(f"Job handler for '{job.job_type}' is not implemented yet.")


class Command(BaseCommand):
    help = "Run the local persistent background worker processing GenerationJob records."

    def add_arguments(self, parser):
        parser.add_argument(
            "--poll-interval",
            type=float,
            default=1.5,
            help="Seconds to sleep between polling cycles when idle.",
        )
        parser.add_argument(
            "--once",
            action="store_true",
            help="Process at most one pending job and exit (useful for tests/debugging).",
        )

    def handle(self, *args, **options):
        poll_interval = max(0.2, float(options["poll_interval"]))
        once = bool(options["once"])
        stopping = False

        def _handle_stop(signum, frame):
            nonlocal stopping
            stopping = True
            self.stdout.write("Shutdown signal received; finishing current step...")

        signal.signal(signal.SIGINT, _handle_stop)
        signal.signal(signal.SIGTERM, _handle_stop)

        self.stdout.write(
            self.style.SUCCESS(
                f"Worker started (poll_interval={poll_interval}s, once={once})."
            )
        )

        while not stopping:
            job = claim_next_pending_job(
                job_types=[
                    GenerationJob.JobType.SCRIPT_GENERATION,
                    GenerationJob.JobType.STORYBOARD_GENERATION,
                    GenerationJob.JobType.SCENE_PREVIEW,
                    GenerationJob.JobType.AUDIO_GENERATION,
                    GenerationJob.JobType.FINAL_EXPORT,
                ]
            )
            if job is None:
                if once:
                    self.stdout.write("No pending jobs found.")
                    return
                time.sleep(poll_interval)
                continue

            self.stdout.write(f"Claimed job {job.id} [{job.job_type}] (attempt {job.attempt_count})")
            try:
                dispatch_job(job)
                job.refresh_from_db(fields=["status"])
                self.stdout.write(
                    self.style.SUCCESS(f"Job {job.id} finished with status={job.status}")
                )
            except Exception as exc:
                job.refresh_from_db(fields=["status"])
                if job.status != GenerationJob.Status.CANCELLED:
                    job.status = GenerationJob.Status.FAILED
                    job.error_message = str(exc)
                    job.completed_at = timezone.now()
                    job.save(update_fields=["status", "error_message", "completed_at"])
                self.stderr.write(self.style.ERROR(f"Job {job.id} failed: {exc}"))

            if once:
                return
