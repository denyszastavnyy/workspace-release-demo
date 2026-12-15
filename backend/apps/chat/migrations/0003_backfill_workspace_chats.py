from django.db import migrations


def backfill_workspace_chats(apps, schema_editor):
    Workspace = apps.get_model("workspace", "Workspace")
    WorkspaceMember = apps.get_model("workspace", "WorkspaceMember")
    Chat = apps.get_model("chat", "Chat")
    ChatMember = apps.get_model("chat", "ChatMember")

    for workspace in Workspace.objects.iterator():
        general_chat, _ = Chat.objects.get_or_create(
            workspace_id=workspace.id,
            project_id=None,
            defaults={
                "type": "workspace",
                "name": workspace.name,
            },
        )

        workspace_members = WorkspaceMember.objects.filter(
            workspace_id=workspace.id,
        )
        chat_members = [
            ChatMember(
                chat_id=general_chat.id,
                workspace_member_id=workspace_member.id,
            )
            for workspace_member in workspace_members
        ]

        ChatMember.objects.bulk_create(
            chat_members,
            ignore_conflicts=True,
        )


class Migration(migrations.Migration):
    dependencies = [
        ("chat", "0002_alter_chatmember_workspace_member_and_more"),
    ]

    operations = [
        migrations.RunPython(
            backfill_workspace_chats,
            migrations.RunPython.noop,
        ),
    ]
