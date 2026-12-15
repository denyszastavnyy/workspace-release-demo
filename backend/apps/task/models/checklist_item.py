from django.db import models
from django.db.models import Q
from .task import Task

class ChecklistItem(models.Model):
    task = models.ForeignKey(
        Task,
        on_delete=models.CASCADE,
        related_name="checklist_items",
    )
    text = models.CharField(max_length=255)
    is_done = models.BooleanField(default=False)
    position = models.PositiveIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "checklist_items"
        ordering = ("position", "id")

        constraints = [
            models.CheckConstraint(
                condition= Q(position__gt=0),
                name="positive_position_checklist_item",
            ),
            models.UniqueConstraint(
                fields= ("task", "position"),
                name="unique_checklist_item_position",
            ),
        ]

    def __str__(self):
        return self.text