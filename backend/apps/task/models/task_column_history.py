from django.db import models
from django.db.models import F,Q
from apps.board.models import BoardColumn
from django.utils import timezone
from .task import Task


class TaskColumnHistory(models.Model):
    task = models.ForeignKey(
        Task,
        on_delete=models.CASCADE,
        related_name="column_history",
    )
    board_column = models.ForeignKey(
        BoardColumn,
        on_delete=models.SET_NULL,
        related_name="column_history",
        null=True,
    )


    column_type = models.CharField(max_length=15, choices=BoardColumn.ColumnType)
    entered_at = models.DateTimeField(default=timezone.now)
    exited_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        db_table = "task_column_history"
        ordering = ("entered_at", "id")

        constraints = [
            models.UniqueConstraint(
                fields = ("task",),
                condition = Q(exited_at__isnull=True),
                name = "unique_open_task"
            ),
            models.CheckConstraint(
                condition = (Q(exited_at__isnull=True)
                | Q(exited_at__gte=F("entered_at"))),
                name="history_exit_not_before_entry"
            ),

        ]



