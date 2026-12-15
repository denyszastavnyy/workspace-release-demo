from rest_framework.decorators import api_view
from rest_framework.response import Response

from apps.task.models import Task


@api_view(["GET"])
def search_tasks(request):
    query = request.GET.get("q", "")[:100]
    tasks = Task.objects.filter(title__icontains=query)
    return Response([{"id": t.id, "title": t.title} for t in tasks])
