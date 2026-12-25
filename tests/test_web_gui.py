from suyziss_tg.web_gui import app


def test_mobile_gui_routes_are_registered():
    paths = {route.path for route in app.routes}
    assert "/" in paths
    assert "/api/state" in paths
    assert "/api/dialogs" in paths
    assert "/api/chats/{chat_id}/messages" in paths


def test_api_documentation_is_not_exposed():
    assert app.docs_url is None
    assert app.redoc_url is None
