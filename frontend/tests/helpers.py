def verify_frontend_html(response, request=None, marker=None, **kwargs):
    content_type = response.headers.get("content-type", "")
    assert "text/html" in content_type, f"Expected HTML response, got: {content_type}"
    text = response.text
    assert "<html" in text.lower(), "Expected HTML document in response"
    if marker:
        assert marker in text, f"Expected marker '{marker}' in HTML response"
    return True


def verify_frontend_asset(response, request=None, expected_subtype=None, **kwargs):
    content_type = response.headers.get("content-type", "")
    assert content_type, "Missing content-type in static asset response"
    if expected_subtype:
        assert (
            expected_subtype in content_type
        ), f"Expected content-type containing '{expected_subtype}', got: {content_type}"
    return True


def verify_response_contains_all(response, request=None, markers=None, **kwargs):
    text = response.text
    assert isinstance(markers, list) and markers, "Expected non-empty list of markers"
    missing = [marker for marker in markers if marker not in text]
    assert not missing, f"Response body is missing markers: {missing}"
    return True
