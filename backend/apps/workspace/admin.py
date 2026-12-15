from django.contrib import admin

from .models import Workspace, WorkspaceMember


class WorkspaceMemberInline(admin.TabularInline):
    model = WorkspaceMember
    extra = 0


@admin.register(Workspace)
class WorkspaceAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "status", "created_at")
    list_filter = ("status",)
    search_fields = ("name", "description")
    inlines = (WorkspaceMemberInline,)


@admin.register(WorkspaceMember)
class WorkspaceMemberAdmin(admin.ModelAdmin):
    list_display = ("id", "workspace", "user", "role", "joined_at")
    list_filter = ("role",)
    search_fields = (
        "workspace__name",
        "user__username",
        "user__email",
    )
    list_select_related = ("workspace", "user")
