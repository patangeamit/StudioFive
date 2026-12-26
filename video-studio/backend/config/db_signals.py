import logging
from django.db.backends.signals import connection_created
from django.dispatch import receiver

logger = logging.getLogger(__name__)

_registered = False


@receiver(connection_created)
def configure_sqlite_connection(sender, connection, **kwargs):
    """Enable WAL mode and safe concurrency pragmas for SQLite connections.

    On PostgreSQL (future migration), this handler is a no-op because Postgres
    handles concurrent writers natively via MVCC and row-level locking.
    """
    if connection.vendor != "sqlite":
        return

    with connection.cursor() as cursor:
        cursor.execute("PRAGMA journal_mode=WAL;")
        cursor.execute("PRAGMA synchronous=NORMAL;")
        cursor.execute("PRAGMA busy_timeout=5000;")
        cursor.execute("PRAGMA foreign_keys=ON;")


def register_db_signals() -> None:
    global _registered
    if not _registered:
        _registered = True
