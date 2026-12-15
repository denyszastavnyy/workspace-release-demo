from django.db import models

from apps.workspace.models import WorkspaceMember

from .chat import Chat

class ChatMember(models.Model):
    chat =  models.ForeignKey(
        Chat,
        on_delete=models.CASCADE,
        related_name="members",
    )
    workspace_member = models.ForeignKey(
        WorkspaceMember,
        on_delete=models.CASCADE,
        related_name="chat_memberships",
    )
    joined_at = models.DateTimeField(auto_now_add=True)
    last_read_at = models.DateTimeField(null=True, blank=True)
    is_muted = models.BooleanField(default=False)

    class Meta:
        db_table = "chat_member"
        constraints = [
            models.UniqueConstraint(
                fields=["chat", "workspace_member"],
                name="unique_chat_member",
            )
        ]