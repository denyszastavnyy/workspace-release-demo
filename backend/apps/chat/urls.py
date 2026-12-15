from django.urls import path

from .views import (
    ChatMembershipView,
    ChatMemberView,
    ChatMembersView,
    ChatMessagesView,
    ChatReadView,
    ChatsView,
    ChatView,
    MessageView,
)

urlpatterns = [
    path("", ChatsView.as_view(), name="chat-list"),
    path("<int:chat_pk>/", ChatView.as_view(), name="chat-get"),
    path("<int:chat_pk>/messages/",ChatMessagesView.as_view(), name="chat-message-list"),
    path("<int:chat_pk>/messages/<int:message_pk>/",MessageView.as_view(),name="chat-message-detail"),
    path("<int:chat_pk>/members/",ChatMembersView.as_view(),name="chat-member-list"),
    path("<int:chat_pk>/members/<int:member_pk>/",ChatMemberView.as_view(),name="chat-member-detail"),
    path("<int:chat_pk>/membership/",ChatMembershipView.as_view(),name="chat-membership"),
    path("<int:chat_pk>/read/",ChatReadView.as_view(),name="chat-mark-read"),
]
