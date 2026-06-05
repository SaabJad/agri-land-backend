from app.api.v1 import api_router


def test_existing_diagnosis_routes_remain_registered():
    route_paths = {route.path for route in api_router.routes}

    assert "/plots/{plot_id}/diagnosis" in route_paths
    assert "/diagnosis-sessions/{session_id}/messages" in route_paths
    assert "/diagnosis-sessions/{session_id}" in route_paths
