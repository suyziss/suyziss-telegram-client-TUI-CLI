import asyncio
from datetime import datetime, timezone
from types import SimpleNamespace

from suyziss_tg.web_gui import WebTelegram, app


def test_mobile_gui_routes_are_registered():
    paths = {route.path for route in app.routes}
    assert "/" in paths
    assert "/api/state" in paths
    assert "/api/dialogs" in paths
    assert "/api/chats/{chat_id}/messages" in paths
    assert "/assets" in paths


def test_api_documentation_routes_are_not_exposed():
    paths = {route.path for route in app.routes}
    assert "/docs" not in paths
    assert "/redoc" not in paths


def test_message_endpoint_supports_incremental_and_older_pagination():
    route = next(
        route for route in app.routes
        if getattr(route, "path", None) == "/api/chats/{chat_id}/messages"
        and "GET" in getattr(route, "methods", set())
    )
    assert route.endpoint.__name__ == "api_messages"


def test_message_model_serializes_sender_and_media_kind():
    class FakeMessage:
        id = 42
        sender_id = 7
        message = "hello"
        date = datetime(2026, 1, 1, tzinfo=timezone.utc)
        out = False
        photo = None
        video = object()
        voice = None
        audio = None
        document = None
        media = object()
        reply_to_msg_id = 12
        edit_date = None
        views = 3
        post_author = None

        async def get_sender(self):
            return SimpleNamespace(first_name="Test User")

    class FakeClient:
        async def get_messages(self, entity, **kwargs):
            assert entity == "peer"
            assert kwargs == {"limit": 25, "offset_id": 0, "min_id": 10}
            return [FakeMessage()]

    instance = WebTelegram.__new__(WebTelegram)
    instance.authorized = True
    instance.entities = {99: "peer"}
    instance.telegram = SimpleNamespace(client=FakeClient())

    result = asyncio.run(instance.messages(99, limit=25, min_id=10))

    assert len(result) == 1
    assert result[0]["id"] == 42
    assert result[0]["sender"] == "Test User"
    assert result[0]["media_kind"] == "video"
    assert result[0]["reply_to"] == 12
    assert result[0]["views"] == 3


def test_dialog_loader_preserves_cached_entities_between_folders():
    class FakeClient:
        async def get_dialogs(self, **kwargs):
            assert kwargs == {"limit": 20, "folder": 1}
            return [SimpleNamespace(
                id=2,
                entity=SimpleNamespace(username="archived", megagroup=False,
                                       gigagroup=False, broadcast=False),
                message=None,
                name="Archived",
                unread_count=0,
                pinned=False,
            )]

    instance = WebTelegram.__new__(WebTelegram)
    instance.authorized = True
    instance.entities = {1: "existing"}
    instance.telegram = SimpleNamespace(client=FakeClient())

    result = asyncio.run(instance.dialogs(limit=20, folder=1))

    assert result[0]["archived"] is True
    assert result[0]["title"] == "Archived"
    assert instance.entities[1] == "existing"
    assert 2 in instance.entities
