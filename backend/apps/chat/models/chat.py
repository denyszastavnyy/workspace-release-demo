from django.db import models

from apps.workspace.models import Workspace
from apps.project.models import Project
from django.db.models import Q


class Chat(models.Model):
    class Type (models.TextChoices):
        WORKSPACE = "workspace", "Workspace"
        PROJECT = "project", "Project"
    type = models.CharField(max_length = 20, choices = Type)
    workspace = models.ForeignKey(
        Workspace,
        on_delete = models.CASCADE,
        related_name = "chats",
    )
    project = models.OneToOneField(
        Project,
        on_delete = models.CASCADE,
        related_name = "chat",
        blank = True,
        null = True,
    )
    name = models.CharField(max_length = 50, blank = True, default = "")
    created_at = models.DateTimeField(auto_now_add = True)
    updated_at = models.DateTimeField(auto_now = True)

    class Meta:
        db_table = "chat"
        constraints = [
            models.UniqueConstraint(
                fields = ["workspace"],
                condition = Q(project__isnull = True),
                name = "unique_workspace_chat",
            ),
            models.CheckConstraint(
                condition = (
                    Q(type="workspace", project__isnull = True)
                    | Q(type="project", project__isnull=False)
                ),
                name = "valid_chat_type_and_project",
            ),
        ]