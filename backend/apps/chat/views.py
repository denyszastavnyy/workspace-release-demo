from django.shortcuts import get_object_or_404
from django.db.models import Count, F, IntegerField, OuterRef, Q, Subquery, Value
from django.db.models.functions import Coalesce
from rest_framework import status
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from drf_spectacular.utils import OpenApiParameter, OpenApiTypes, extend_schema
from django.utils import timezone

from apps.workspace.models import Workspace

from .models import Chat, Message, ChatMember
from .serializers import (
    ChatMemberSerializer,
    ChatSerializer,
    CurrentChatMembershipSerializer,
    MessageSerializer,
    SendMessageSerializer,
    UpdateChatMembershipSerializer,
    UpdateMessageSerializer,
)


def chat_queryset_for_user(user):
    current_last_read_at = ChatMember.objects.filter(
        chat_id=OuterRef("chat_id"),
        workspace_member__user=user,
    ).values("last_read_at")[:1]

    unread_messages = (
        Message.objects
        .filter(
            chat_id=OuterRef("pk"),
            deleted_at__isnull=True,
        )
        .exclude(sender=user)
        .annotate(
            current_last_read_at=Subquery(current_last_read_at),
        )
        .filter(
            Q(current_last_read_at__isnull=True)
            | Q(created_at__gt=F("current_last_read_at"))
        )
        .order_by()
        .values("chat_id")
        .annotate(total=Count("id"))
        .values("total")
    )

    return (
        Chat.objects
        .annotate(
            members_count=Count("members", distinct=True),
            unread_count=Coalesce(
                Subquery(
                    unread_messages,
                    output_field=IntegerField(),
                ),
                Value(0),
            ),
        )
        .filter(
            members__workspace_member__user=user,
        )
        .distinct()
    )


def ensure_chat_can_be_modified (chat):
    if chat.workspace.status == Workspace.Status.ARCHIVED:
        raise ValidationError({
            "workspace": "Archived workspace chat cannot be modified."
        })


class ChatsView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        summary="List workspace chats",
        description=(
            "Returns chats from the selected workspace in which the authenticated user is a chat member."
        ),
        parameters=[
            OpenApiParameter(
                name="workspace_id",
                type=OpenApiTypes.INT,
                location=OpenApiParameter.QUERY,
                required=True,
            ),
        ],
        responses={200: ChatSerializer(many=True)},
        tags=["Chats"],
    )
    def get(self, request):
        workspace_id = request.query_params.get('workspace_id')
        if workspace_id is None:
            raise ValidationError({"workspace_id": "Workspace id is required."})

        workspace = get_object_or_404(
            Workspace,
            id=workspace_id,
            workspace_members__user = request.user
        )

        chats = (
            chat_queryset_for_user(request.user)
            .filter(workspace=workspace)
        )
        serializer = ChatSerializer(chats, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK,)


class ChatView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        summary="Get chat",
        description=(
            "Returns a chat when the authenticated user is a member of that chat."
        ),
        responses={200: ChatSerializer},
        tags=["Chats"],
    )
    def get(self, request, chat_pk):
        chat = get_object_or_404(
            chat_queryset_for_user(request.user),
            id=chat_pk,
        )

        serializer = ChatSerializer(chat)

        return Response(
            serializer.data,
            status=status.HTTP_200_OK,
        )

class ChatMessagesView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        summary="List chat messages",
        description=(
                "Returns messages from a chat in which the authenticated user is a member."
        ),
        responses={
            200: MessageSerializer(many=True),
        },
        tags=["Chats"],
    )
    def get(self, request, chat_pk):
        chat = get_object_or_404(
            Chat,
            id=chat_pk,
            members__workspace_member__user=request.user,
        )

        messages = Message.objects.filter(
            chat=chat,
            deleted_at__isnull=True,
        ).select_related(
            "sender",
            "reply_to",
            "reply_to__sender",
        )

        serializer = MessageSerializer(messages, many=True)

        return Response(serializer.data, status=status.HTTP_200_OK,)


    @extend_schema(
        summary="Send chat message",
        description=(
                "Creates a message in a chat in which the authenticated user is a member."
        ),
        request=SendMessageSerializer,
        responses={
            201: MessageSerializer,
        },
        tags=["Chats"],
    )
    def post (self, request, chat_pk):
        chat = get_object_or_404(
            Chat.objects.select_related(
                "workspace",
            ),
            id=chat_pk,
            members__workspace_member__user=request.user,
        )
        ensure_chat_can_be_modified(chat)

        serializer = SendMessageSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        original_message = serializer.validated_data.get("reply_to")

        if (
            original_message is not None
            and original_message.chat_id != chat_pk
        ):
            raise ValidationError({
                "reply_to_message_id": (
                    "Reply message must belong to the same chat."
                )
            })

        message = serializer.save(
            chat=chat,
            sender=request.user,
        )
        response_serializer = MessageSerializer(message)
        return Response(response_serializer.data, status=status.HTTP_201_CREATED,)


class MessageView(APIView):
    permission_classes = [IsAuthenticated]
    @extend_schema(
        summary="Get message",
        description=(
                "Returns a message from a chat in which the authenticated user is a member."
        ),
        responses={
            200: MessageSerializer,
        },
        tags=["Chats"],
    )

    def get (self, request, chat_pk, message_pk):
        chat = get_object_or_404(
            Chat,
            id=chat_pk,
            members__workspace_member__user=request.user,
        )
        message = get_object_or_404(
            Message.objects.select_related(
                "sender",
                "reply_to__sender",
            ),
            id=message_pk,
            chat=chat,
            deleted_at__isnull=True,
        )

        serializer = MessageSerializer(message, many=False)

        return Response(serializer.data, status=status.HTTP_200_OK,)



    @extend_schema(
        summary="Update message",
        description=(
            "Updates a message created by the authenticated user."
        ),
        request=UpdateMessageSerializer,
        responses={
            200: MessageSerializer,
        },
        tags=["Chats"],
    )

    def patch(self, request, chat_pk, message_pk):
        chat = get_object_or_404(
            Chat.objects.select_related(
                "workspace",
            ),
            id=chat_pk,
            members__workspace_member__user=request.user,
        )
        ensure_chat_can_be_modified(chat)

        message = get_object_or_404(
            Message.objects.select_related("sender", "reply_to__sender"),
            id=message_pk,
            chat=chat,
            sender=request.user,
            deleted_at__isnull=True,
        )

        serializer = UpdateMessageSerializer(
            message,
            data=request.data,
        )
        serializer.is_valid(raise_exception=True)

        updated_message = serializer.save()

        response_serializer = MessageSerializer(
            updated_message
        )

        return Response(
            response_serializer.data,
            status=status.HTTP_200_OK,
        )

    @extend_schema(
        summary="Delete message",
        description=(
                "Soft-deletes a message created by the "
                "authenticated user."
        ),
        request=None,
        responses={
            200: MessageSerializer,
        },
        tags=["Chats"],
    )

    def delete(self, request, chat_pk, message_pk):
        chat = get_object_or_404(
            Chat.objects.select_related(
                "workspace",
            ),
            id=chat_pk,
            members__workspace_member__user=request.user,
        )
        ensure_chat_can_be_modified(chat)

        message = get_object_or_404(
            Message.objects.select_related("sender", "reply_to__sender"),
            id=message_pk,
            chat=chat,
            sender=request.user,
            deleted_at__isnull=True,
        )

        message.text = ""
        message.deleted_at = timezone.now()

        message.save(
            update_fields=(
                "text",
                "deleted_at",
            )
        )

        serializer = MessageSerializer(message)

        return Response(
            serializer.data,
            status=status.HTTP_200_OK,
        )

class ChatMembersView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        summary="List chat members",
        description=(
            "Returns members of a chat in which the authenticated user is a member."),
        responses={
            200: ChatMemberSerializer(many=True),
        },
        tags=["Chats"],
    )
    def get(self, request, chat_pk):
        chat = get_object_or_404(
            Chat,
            id=chat_pk,
            members__workspace_member__user=request.user,
        )

        chat_members = ChatMember.objects.filter(
            chat=chat,).select_related("workspace_member__user")

        serializer = ChatMemberSerializer(chat_members, many=True)

        return Response(serializer.data, status=status.HTTP_200_OK,)


class ChatMemberView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        summary="Get chat member",
        description=(
            "Returns a member of a chat"
        ),
        responses={
            200: ChatMemberSerializer,
        },
        tags=["Chats"],
    )
    def get(self, request, chat_pk, member_pk):
        chat = get_object_or_404(
            Chat,
            id=chat_pk,
            members__workspace_member__user=request.user,
        )

        chat_member = get_object_or_404(
            ChatMember.objects.select_related(
                "workspace_member__user",
            ),
            id=member_pk,
            chat=chat,
        )

        serializer = ChatMemberSerializer(
            chat_member
        )

        return Response(
            serializer.data,
            status=status.HTTP_200_OK,
        )


class ChatReadView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        summary="Mark chat as read",
        description=(
            "Updates last_read_at for the authenticated user's chat membership."
        ),
        request=None,
        responses={
            200: CurrentChatMembershipSerializer,
        },
        tags=["Chats"],
    )
    def post(self, request, chat_pk):
        chat_member = get_object_or_404(
            ChatMember.objects.select_related(
                "chat",
                "workspace_member",
            ),
            chat_id=chat_pk,
            workspace_member__user=request.user,
        )

        chat_member.last_read_at = timezone.now()

        chat_member.save(update_fields=("last_read_at",))

        serializer = CurrentChatMembershipSerializer(
            chat_member
        )

        return Response(
            serializer.data,
            status=status.HTTP_200_OK,
        )


class ChatMembershipView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        summary="Get current chat membership",
        description=(
            "Returns the authenticated user's membership settings for the selected chat."
        ),
        responses={
            200: CurrentChatMembershipSerializer,
        },
        tags=["Chats"],
    )

    def get(self, request, chat_pk):
        chat_member = get_object_or_404(
            ChatMember.objects.select_related(
                "chat",
                "workspace_member",
            ),
            chat_id=chat_pk,
            workspace_member__user=request.user,
        )

        serializer = CurrentChatMembershipSerializer(chat_member)

        return Response(
            serializer.data,
            status=status.HTTP_200_OK,
        )

    @extend_schema(
        summary="Update current chat membership",
        description=(
            "Updates the authenticated user's settings for the selected chat."
        ),
        request=UpdateChatMembershipSerializer,
        responses={
            200: CurrentChatMembershipSerializer,
        },
        tags=["Chats"],
    )
    def patch(self, request, chat_pk):
        chat_member = get_object_or_404(
            ChatMember.objects.select_related(
                "chat",
                "workspace_member",
            ),
            chat_id=chat_pk,
            workspace_member__user=request.user,
        )

        serializer = UpdateChatMembershipSerializer(
            chat_member,
            data=request.data,
            partial=True,
        )

        serializer.is_valid(raise_exception=True)
        updated_chat_member = serializer.save()

        response_serializer = CurrentChatMembershipSerializer(
            updated_chat_member
        )

        return Response(
            response_serializer.data,
            status=status.HTTP_200_OK,
        )
