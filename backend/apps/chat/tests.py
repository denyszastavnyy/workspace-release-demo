from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from apps.project.models import Project
from apps.workspace.models import Workspace, WorkspaceMember

from .models import Chat, ChatMember, Message


User = get_user_model()


class ChatModelTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(
            username="chat-owner",
            email="chat-owner@example.com",
            password="StrongTestPassword123!",
        )
        self.member = User.objects.create_user(
            username="chat-member",
            email="chat-member@example.com",
            password="StrongTestPassword123!",
        )
        self.other_owner = User.objects.create_user(
            username="other-chat-owner",
            email="other-chat-owner@example.com",
            password="StrongTestPassword123!",
        )

        self.workspace = Workspace.objects.create(name="Chat workspace")
        self.other_workspace = Workspace.objects.create(name="Other workspace")
        self.owner_membership = WorkspaceMember.objects.create(
            workspace=self.workspace,
            user=self.owner,
            role=WorkspaceMember.Role.OWNER,
        )
        self.member_membership = WorkspaceMember.objects.create(
            workspace=self.workspace,
            user=self.member,
            role=WorkspaceMember.Role.MEMBER,
        )
        self.other_owner_membership = WorkspaceMember.objects.create(
            workspace=self.other_workspace,
            user=self.other_owner,
            role=WorkspaceMember.Role.OWNER,
        )

        self.project = Project.objects.create(
            workspace=self.workspace,
            name="Chat project",
            created_by=self.owner,
        )
        self.other_project = Project.objects.create(
            workspace=self.workspace,
            name="Other chat project",
            created_by=self.owner,
        )

    def create_workspace_chat(self, workspace=None):
        return Chat.objects.create(
            workspace=workspace or self.workspace,
            type=Chat.Type.WORKSPACE,
            name="General",
        )

    def create_project_chat(self, project=None):
        project = project or self.project
        return Chat.objects.create(
            workspace=project.workspace,
            project=project,
            type=Chat.Type.PROJECT,
            name=project.name,
        )

    def test_workspace_chat_can_be_created(self):
        chat = self.create_workspace_chat()

        self.assertEqual(chat.workspace, self.workspace)
        self.assertIsNone(chat.project)
        self.assertEqual(chat.type, Chat.Type.WORKSPACE)

    def test_database_prevents_two_workspace_chats_for_same_workspace(self):
        self.create_workspace_chat()

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                self.create_workspace_chat()

    def test_different_workspaces_can_have_workspace_chats(self):
        first_chat = self.create_workspace_chat()
        second_chat = self.create_workspace_chat(self.other_workspace)

        self.assertNotEqual(first_chat.workspace_id, second_chat.workspace_id)

    def test_project_chat_can_be_created(self):
        chat = self.create_project_chat()

        self.assertEqual(chat.workspace, self.workspace)
        self.assertEqual(chat.project, self.project)
        self.assertEqual(chat.type, Chat.Type.PROJECT)

    def test_database_prevents_project_chat_without_project(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Chat.objects.create(
                    workspace=self.workspace,
                    type=Chat.Type.PROJECT,
                    name="Invalid project chat",
                )

    def test_database_prevents_workspace_chat_with_project(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Chat.objects.create(
                    workspace=self.workspace,
                    project=self.project,
                    type=Chat.Type.WORKSPACE,
                    name="Invalid workspace chat",
                )

    def test_database_prevents_two_chats_for_same_project(self):
        self.create_project_chat()

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                self.create_project_chat()

    def test_chat_can_have_multiple_members(self):
        chat = self.create_workspace_chat()

        ChatMember.objects.create(
            chat=chat,
            workspace_member=self.owner_membership,
        )
        ChatMember.objects.create(
            chat=chat,
            workspace_member=self.member_membership,
        )

        self.assertEqual(chat.members.count(), 2)

    def test_member_can_belong_to_multiple_chats(self):
        workspace_chat = self.create_workspace_chat()
        project_chat = self.create_project_chat()

        ChatMember.objects.create(
            chat=workspace_chat,
            workspace_member=self.owner_membership,
        )
        ChatMember.objects.create(
            chat=project_chat,
            workspace_member=self.owner_membership,
        )

        self.assertEqual(self.owner_membership.chat_memberships.count(), 2)

    def test_database_prevents_duplicate_chat_member(self):
        chat = self.create_workspace_chat()
        ChatMember.objects.create(
            chat=chat,
            workspace_member=self.owner_membership,
        )

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                ChatMember.objects.create(
                    chat=chat,
                    workspace_member=self.owner_membership,
                )

    def test_chat_member_defaults(self):
        chat_member = ChatMember.objects.create(
            chat=self.create_workspace_chat(),
            workspace_member=self.owner_membership,
        )

        self.assertFalse(chat_member.is_muted)
        self.assertIsNone(chat_member.last_read_at)

    def test_message_can_reply_to_another_message(self):
        chat = self.create_workspace_chat()
        original = Message.objects.create(
            chat=chat,
            sender=self.owner,
            text="Original message",
        )
        reply = Message.objects.create(
            chat=chat,
            sender=self.member,
            reply_to=original,
            text="Reply message",
        )

        self.assertEqual(reply.reply_to, original)
        self.assertEqual(list(original.replies.all()), [reply])

    def test_deleting_sender_keeps_message_and_sets_sender_to_null(self):
        chat = self.create_workspace_chat()
        message = Message.objects.create(
            chat=chat,
            sender=self.member,
            text="Message that must remain",
        )

        self.member.delete()
        message.refresh_from_db()

        self.assertIsNone(message.sender)
        self.assertEqual(message.text, "Message that must remain")

    def test_deleting_chat_cascades_to_messages(self):
        chat = self.create_workspace_chat()
        message = Message.objects.create(
            chat=chat,
            sender=self.owner,
            text="Message to delete with chat",
        )
        message_id = message.id

        chat.delete()

        self.assertFalse(Message.objects.filter(id=message_id).exists())

    def test_deleting_replied_message_keeps_reply_and_sets_reply_to_null(self):
        chat = self.create_workspace_chat()
        original = Message.objects.create(
            chat=chat,
            sender=self.owner,
            text="Original message",
        )
        reply = Message.objects.create(
            chat=chat,
            sender=self.member,
            reply_to=original,
            text="Reply message",
        )

        original.delete()
        reply.refresh_from_db()

        self.assertIsNone(reply.reply_to)
        self.assertEqual(reply.text, "Reply message")

    def test_messages_are_ordered_newest_first(self):
        chat = self.create_workspace_chat()
        older_message = Message.objects.create(
            chat=chat,
            sender=self.owner,
            text="Older message",
        )
        newer_message = Message.objects.create(
            chat=chat,
            sender=self.owner,
            text="Newer message",
        )

        self.assertEqual(
            list(chat.messages.values_list("id", flat=True)),
            [newer_message.id, older_message.id],
        )


class ChatAPITests(APITestCase):
    def setUp(self):
        self.owner = User.objects.create_user(
            username="chat-api-owner",
            email="chat-api-owner@example.com",
            password="StrongTestPassword123!",
        )
        self.member = User.objects.create_user(
            username="chat-api-member",
            email="chat-api-member@example.com",
            password="StrongTestPassword123!",
        )
        self.outsider = User.objects.create_user(
            username="chat-api-outsider",
            email="chat-api-outsider@example.com",
            password="StrongTestPassword123!",
        )
        self.workspace = Workspace.objects.create(name="Chat API workspace")
        self.owner_workspace_member = WorkspaceMember.objects.create(
            workspace=self.workspace,
            user=self.owner,
            role=WorkspaceMember.Role.OWNER,
        )
        self.member_workspace_member = WorkspaceMember.objects.create(
            workspace=self.workspace,
            user=self.member,
            role=WorkspaceMember.Role.MEMBER,
        )
        self.chat = Chat.objects.create(
            workspace=self.workspace,
            type=Chat.Type.WORKSPACE,
            name="General",
        )
        self.owner_chat_member = ChatMember.objects.create(
            chat=self.chat,
            workspace_member=self.owner_workspace_member,
        )
        self.member_chat_member = ChatMember.objects.create(
            chat=self.chat,
            workspace_member=self.member_workspace_member,
        )
        self.client.force_authenticate(user=self.owner)

    def create_read_and_unread_messages(self):
        read_message = Message.objects.create(
            chat=self.chat,
            sender=self.member,
            text="Already read",
        )
        self.owner_chat_member.last_read_at = read_message.created_at
        self.owner_chat_member.save(update_fields=("last_read_at",))

        Message.objects.create(
            chat=self.chat,
            sender=self.member,
            text="Unread",
        )
        Message.objects.create(
            chat=self.chat,
            sender=self.owner,
            text="Own message",
        )

    def test_chat_list_returns_member_and_unread_counts(self):
        self.create_read_and_unread_messages()

        response = self.client.get(
            reverse("chat-list"),
            {"workspace_id": self.workspace.id},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data[0]["members_count"], 2)
        self.assertEqual(response.data[0]["unread_count"], 1)

    def test_get_chat_member(self):
        response = self.client.get(
            reverse(
                "chat-member-detail",
                args=[self.chat.id, self.member_chat_member.id],
            )
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["id"], self.member_chat_member.id)
        self.assertEqual(response.data["user"]["id"], self.member.id)

    def test_get_current_chat_membership(self):
        self.create_read_and_unread_messages()

        response = self.client.get(
            reverse("chat-membership", args=[self.chat.id])
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["id"], self.owner_chat_member.id)
        self.assertEqual(response.data["unread_count"], 1)
        self.assertFalse(response.data["is_muted"])

    def test_update_current_chat_membership_mute_setting(self):
        response = self.client.patch(
            reverse("chat-membership", args=[self.chat.id]),
            {"is_muted": True},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data["is_muted"])
        self.owner_chat_member.refresh_from_db()
        self.assertTrue(self.owner_chat_member.is_muted)

    def test_mark_chat_as_read(self):
        self.create_read_and_unread_messages()

        response = self.client.post(
            reverse("chat-mark-read", args=[self.chat.id])
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["unread_count"], 0)
        self.owner_chat_member.refresh_from_db()
        self.assertIsNotNone(self.owner_chat_member.last_read_at)

    def test_outsider_cannot_get_chat_membership(self):
        self.client.force_authenticate(user=self.outsider)

        response = self.client.get(
            reverse("chat-membership", args=[self.chat.id])
        )

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_archived_workspace_blocks_message_mutations_but_allows_reading(self):
        message = Message.objects.create(
            chat=self.chat,
            sender=self.owner,
            text="Message before archive",
        )
        self.workspace.status = Workspace.Status.ARCHIVED
        self.workspace.save(update_fields=("status",))

        responses = (
            self.client.post(
                reverse("chat-message-list", args=[self.chat.id]),
                {"text": "New message"},
                format="json",
            ),
            self.client.patch(
                reverse(
                    "chat-message-detail",
                    args=[self.chat.id, message.id],
                ),
                {"text": "Updated message"},
                format="json",
            ),
            self.client.delete(
                reverse(
                    "chat-message-detail",
                    args=[self.chat.id, message.id],
                )
            ),
        )

        for response in responses:
            with self.subTest(status_code=response.status_code):
                self.assertEqual(
                    response.status_code,
                    status.HTTP_400_BAD_REQUEST,
                )

        read_response = self.client.get(
            reverse("chat-message-list", args=[self.chat.id])
        )
        self.assertEqual(read_response.status_code, status.HTTP_200_OK)

        message.refresh_from_db()
        self.assertEqual(message.text, "Message before archive")
        self.assertIsNone(message.deleted_at)
