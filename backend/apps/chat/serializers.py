from rest_framework import serializers
from django.contrib.auth import get_user_model
from django.utils import timezone

from .models import Chat, ChatMember, Message

User = get_user_model()

class ChatSerializer(serializers.ModelSerializer):
    workspace_id = serializers.IntegerField(read_only=True)
    project_id = serializers.IntegerField(read_only=True)
    members_count = serializers.IntegerField(read_only=True)
    unread_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = Chat
        fields = (
            "id",
            "name",
            "type",
            "workspace_id",
            "project_id",
            "members_count",
            "unread_count",
            "created_at",
            "updated_at",
        )
        read_only_fields = fields

class ChatUserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = (
            "id",
            "username",
            "first_name",
            "last_name",
            "avatar_url",
        )
        read_only_fields = fields

class ReplyMessageSerializer(serializers.ModelSerializer):
    sender = ChatUserSerializer(read_only=True)

    class Meta:
        model = Message
        fields = (
            "id",
            "sender",
            "text",
            "deleted_at",
        )
        read_only_fields = fields

class MessageSerializer(serializers.ModelSerializer):
    chat_id = serializers.IntegerField(read_only=True)
    sender = ChatUserSerializer(read_only=True)
    reply_to = ReplyMessageSerializer(read_only=True)

    class Meta:
        model = Message
        fields = (
            "id",
            "chat_id",
            "sender",
            "reply_to",
            "text",
            "created_at",
            "edited_at",
            "deleted_at",
        )
        read_only_fields = fields

class SendMessageSerializer(serializers.ModelSerializer):
    reply_to_message_id = serializers.PrimaryKeyRelatedField(
        source = "reply_to",
        queryset = Message.objects.all(),
        required = False,
        allow_null = True,
    )

    class Meta:
        model = Message
        fields = (
            "text",
            "reply_to_message_id"
        )

class UpdateMessageSerializer(serializers.ModelSerializer):

    class Meta:
        model = Message
        fields = (
            "text",
        )

    def update (self, instance, validated_data):
        instance.text = validated_data["text"]
        instance.edited_at = timezone.now()
        instance.save(
            update_fields = (
                "text",
                "edited_at",
            )
        )
        return instance

class ChatMemberSerializer(serializers.ModelSerializer):
    user = ChatUserSerializer(
        source="workspace_member.user",
        read_only=True,
    )
    workspace_member_id = serializers.IntegerField(read_only=True)
    workspace_role = serializers.CharField(
        source="workspace_member.role",
        read_only=True)

    class Meta:
        model = ChatMember
        fields = (
            "id",
            "workspace_member_id",
            "user",
            "workspace_role",
            "joined_at",
        )
        read_only_fields = fields


class CurrentChatMembershipSerializer(serializers.ModelSerializer):
    chat_id = serializers.IntegerField(read_only=True)
    workspace_member_id = serializers.IntegerField(read_only=True)
    unread_count = serializers.SerializerMethodField()

    class Meta:
        model = ChatMember
        fields = (
            "id",
            "chat_id",
            "workspace_member_id",
            "last_read_at",
            "is_muted",
            "unread_count",
        )
        read_only_fields = fields

    def get_unread_count(self, chat_member):
        unread_messages = Message.objects.filter(
            chat=chat_member.chat,
            deleted_at__isnull=True,
        ).exclude(
            sender_id=chat_member.workspace_member.user_id,
        )

        if chat_member.last_read_at is not None:
            unread_messages = unread_messages.filter(
                created_at__gt=chat_member.last_read_at,
            )

        return unread_messages.count()


class UpdateChatMembershipSerializer(serializers.ModelSerializer):
    class Meta:
        model = ChatMember
        fields = (
            "is_muted",
        )
