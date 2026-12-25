from suyziss_tg.web_gui import app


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
