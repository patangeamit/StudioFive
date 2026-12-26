from django.db import connection, transaction
from django.db.models import F
from django.utils import timezone
from .models import GenerationJob


def claim_next_pending_job(job_types: list[str] | None = None) -> GenerationJob | None:
    """Atomically claim one pending job in a DB-portable way.

    - On PostgreSQL: uses SELECT ... FOR UPDATE SKIP LOCKED.
    - On SQLite: uses an atomic conditional UPDATE inside transaction.atomic()
      paired with WAL mode and busy_timeout.
    """
    qs = GenerationJob.objects.filter(status=GenerationJob.Status.PENDING).order_by("created_at")
    if job_types:
        qs = qs.filter(job_type__in=job_types)

    now = timezone.now()

    if connection.vendor == "postgresql":
        with transaction.atomic():
            job = qs.select_for_update(skip_locked=True).first()
            if job is None:
                return None
            job.status = GenerationJob.Status.RUNNING
            job.started_at = now
            job.attempt_count += 1
            job.save(update_fields=["status", "started_at", "attempt_count"])
            return job

    # SQLite-safe atomic claim loop (avoids double-claiming across workers)
    candidate_ids = list(qs.values_list("id", flat=True)[:10])
    for job_id in candidate_ids:
        updated = GenerationJob.objects.filter(
            pk=job_id,
            status=GenerationJob.Status.PENDING,
        ).update(
            status=GenerationJob.Status.RUNNING,
            started_at=now,
            attempt_count=F("attempt_count") + 1,
        )
        if updated == 1:
            return GenerationJob.objects.get(pk=job_id)

    return None
