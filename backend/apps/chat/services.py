from .models import Chat, ChatMember


def create_workspace_chat(workspace, owner_membership):
    chat = Chat.objects.create(
        workspace=workspace,
        project=None,
        type=Chat.Type.WORKSPACE,
        name="General",
    )

    ChatMember.objects.create(
        chat=chat,
        workspace_member=owner_membership,
    )

    return chat

def add_workspace_member_to_chat(workspace_member):
    general_chat = Chat.objects.get(
        workspace = workspace_member.workspace,
        type = Chat.Type.WORKSPACE,
        project__isnull = True,
    )

    return ChatMember.objects.create(
        chat=general_chat,
        workspace_member=workspace_member,
    )
