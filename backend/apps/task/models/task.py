from django.db import models
from django.db.models import Q
from apps.project.models import Project, Sprint, ProjectMember
from django.conf import settings
from apps.board.models import BoardColumn


User = settings.AUTH_USER_MODEL

class Task(models.Model):
    project = models.ForeignKey(
        Project,
        on_delete=models.CASCADE,
        related_name="tasks",
    )
    sprint = models.ForeignKey(
        Sprint,
        on_delete=models.SET_NULL,
        related_name="tasks",
        null=True,
        blank=True,
    )
    parent_task = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        related_name="subtasks",
        null=True,
        blank=True,
    )
    board_column = models.ForeignKey(
        BoardColumn,
        on_delete=models.SET_NULL,
        related_name="tasks",
        null=True,
        blank=True,
    )
    assignee = models.ForeignKey(
        ProjectMember,
        on_delete=models.SET_NULL,
        related_name="tasks",
        null=True,
        blank=True,
    )

    created_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        related_name="created_tasks",
        null=True,
        blank=True,
    )

    title = models.CharField(max_length=255)
    description = models.TextField(blank=True)

    class Priority(models.TextChoices):
        LOW = "low", "Low"
        MEDIUM = "medium", "Medium"
        HIGH = "high", "High"
        CRITICAL = "critical", "Critical"

    priority = models.CharField(max_length=10, choices=Priority, default=Priority.MEDIUM)
    story_points = models.PositiveIntegerField(null=True, blank=True)
    due_date = models.DateTimeField(null=True, blank=True)
    backlog_order = models.PositiveIntegerField(null=True, blank=True)
    column_position = models.PositiveIntegerField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "tasks"

        constraints = [
            models.UniqueConstraint(
                fields = ["project", "backlog_order"],
                condition = Q(backlog_order__isnull=False),
                name="unique_task_backlog_order",
            ),
            models.UniqueConstraint(
                fields = ["board_column", "column_position"],
                condition = Q(board_column__isnull=False, column_position__isnull=False),
                name="unique_task_column_position",
            ),
            models.CheckConstraint(
                condition = Q(
                    backlog_order__isnull=False,
                    board_column__isnull=True,
                    column_position__isnull=True)
                |
                Q(
                    backlog_order__isnull=True,
                    board_column__isnull=False,
                    column_position__isnull=False),
                name = "task_has_valid_location",
            ),
            models.CheckConstraint(
                condition = Q(backlog_order__isnull=True) | Q(backlog_order__gt=0),
                name = "task_backlog_order_positive",
            ),
            models.CheckConstraint(
                condition=Q(column_position__isnull=True) | Q(column_position__gt=0),
                name="task_column_position_positive",
            ),
            models.CheckConstraint(
                condition=Q(story_points__isnull=True) | Q(story_points__gt=0),
                name="task_story_points_positive",
            ),
        ]

    def __str__(self):
        return self.title

