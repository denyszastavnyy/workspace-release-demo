from rest_framework import serializers

from .models import Task

class TaskSerializer(serializers.ModelSerializer):
    class Meta:
        model = Task
        fields = (
            "id",
            "project",
            "sprint",
            "parent_task",
            "board_column",
            "assignee",
            "created_by",
            "title",
            "description",
            "priority",
            "story_points",
            "due_date",
            "backlog_order",
            "column_position",
            "created_at",
            "updated_at",
            "completed_at",
        )
        read_only_fields = (
            "id",
            "project",
            "board_column",
            "created_by",
            "backlog_order",
            "column_position",
            "created_at",
            "updated_at",
            "completed_at",
        )

    def validate(self, attrs):
        project = self.context["project"]
        assignee = attrs.get("assignee")
        sprint = attrs.get("sprint")
        parent_task = attrs.get("parent_task")

        if assignee is not None and assignee.project_id != project.id:
            raise serializers.ValidationError({"assignee": "Assignee must belong to the same project as the task"})

        if sprint is not None and sprint.scrum.project_id != project.id:
            raise serializers.ValidationError({"sprint": "Sprint must belong to the same project as the task"})

        if  parent_task is not None and parent_task.project_id != project.id:
            raise serializers.ValidationError({"parent_task": "Parent task must belong to the same project as the task"})

        if (
                self.instance is not None
                and parent_task is not None
                and parent_task.id == self.instance.id
        ):
            raise serializers.ValidationError({"parent_task": "A task cannot be its own parent."})
        return attrs


