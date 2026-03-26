def verify_auth_response(response, request=None, **kwargs):
    data = response.json()
    assert "accessToken" in data, "Missing accessToken"
    assert "expiresIn" in data, "Missing expiresIn"
    assert "user" in data, "Missing user"
    user = data["user"]
    assert "id" in user, "Missing user.id"
    assert "email" in user, "Missing user.email"
    assert "gender" in user, "Missing user.gender"
    assert "first_name" in user, "Missing user.first_name"
    assert "last_name" in user, "Missing user.last_name"
    assert "age" in user, "Missing user.age"
    assert "photo_url" in user, "Missing user.photo_url"
    assert isinstance(data["accessToken"], str)
    assert isinstance(data["expiresIn"], int)

    set_cookie = response.headers.get("set-cookie", "")
    assert "refresh_token=" in set_cookie, "Missing refresh_token cookie"
    assert "HttpOnly" in set_cookie, "refresh_token cookie must be HttpOnly"
    return True


def verify_user_response(response, request=None, **kwargs):
    data = response.json()
    assert "id" in data, "Missing id"
    assert "email" in data, "Missing email"
    assert "gender" in data, "Missing gender"
    assert "first_name" in data, "Missing first_name"
    assert "last_name" in data, "Missing last_name"
    assert "age" in data, "Missing age"
    assert "photo_url" in data, "Missing photo_url"
    assert "user_interests" in data, "Missing user_interests"
    assert isinstance(data["id"], str)
    assert isinstance(data["email"], str)
    assert isinstance(data["user_interests"], list)
    return True


def verify_users_list(response, request=None, **kwargs):
    data = response.json()
    assert "items" in data, "Missing items"
    assert "total" in data, "Missing total"
    assert "page" in data, "Missing page"
    assert "size" in data, "Missing size"
    assert isinstance(data["items"], list)
    for item in data["items"]:
        assert "id" in item, "Missing id in item"
        assert "email" in item, "Missing email in item"
        assert "gender" in item, "Missing gender in item"
        assert "first_name" in item, "Missing first_name in item"
        assert "last_name" in item, "Missing last_name in item"
        assert "age" in item, "Missing age in item"
        assert "photo_url" in item, "Missing photo_url in item"
    return True


def verify_mock_users_batch_response(response, request=None, expected_total=50, **kwargs):
    data = response.json()
    age_from = kwargs.get("age_from", 18)
    age_to = kwargs.get("age_to", 100)
    assert data["total_created"] == expected_total, "Unexpected number of created users"
    assert len(data["items"]) == expected_total, "Unexpected number of returned users"

    emails = set()
    ids = set()
    for item in data["items"]:
        assert "id" in item, "Missing id"
        assert "email" in item, "Missing email"
        assert "gender" in item, "Missing gender"
        assert "first_name" in item, "Missing first_name"
        assert "last_name" in item, "Missing last_name"
        assert "age" in item, "Missing age"
        assert "photo_url" in item, "Missing photo_url"
        assert "password" in item, "Missing password"
        assert "transactions_created" in item, "Missing transactions_created"
        assert "ml_vector_created" in item, "Missing ml_vector_created"

        assert item["id"] not in ids, "User ids must be unique"
        assert item["email"] not in emails, "Emails must be unique"
        assert item["gender"] in {"MALE", "FEMALE"}, "Unexpected gender value"
        assert (
            isinstance(item["first_name"], str) and item["first_name"]
        ), "first_name must be filled"
        assert isinstance(item["last_name"], str) and item["last_name"], "last_name must be filled"
        assert age_from <= item["age"] <= age_to, "age must be within requested bounds"
        assert isinstance(item["password"], str) and len(item["password"]) >= 8
        assert item["transactions_created"] > 0, "Mock user must have generated transactions"
        assert item["ml_vector_created"] is True, "ML vector flag must be true"

        ids.add(item["id"])
        emails.add(item["email"])

    return True


def verify_transactions_list(response, request=None, **kwargs):
    data = response.json()
    assert data["total"] == 50, "Expected 50 generated transactions"
    assert len(data["items"]) == 50, "Expected 50 items in response"

    user_ids = {item["user_id"] for item in data["items"]}
    party_rks = {item["party_rk"] for item in data["items"]}
    transaction_rks = [item["transaction_rk"] for item in data["items"]]

    assert len(user_ids) == 1, "All transactions must belong to one user"
    assert len(party_rks) == 1, "All generated transactions must share one party_rk"
    assert len(transaction_rks) == len(set(transaction_rks)), "transaction_rk must be unique"

    for item in data["items"]:
        assert item["merchant_type_code"] is not None, "merchant_type_code must be filled"
        assert item["merchant_nm"] is not None, "merchant_nm must be filled"
        assert "real_transaction_dttm" in item, "Missing transaction datetime"
        assert "is_visible" in item, "Missing visibility flag"
    return True


def verify_transaction_visibility_in_list(
    response, request=None, transaction_id=None, is_visible=None, **kwargs
):
    data = response.json()
    target = next((item for item in data["items"] if item["id"] == transaction_id), None)
    assert target is not None, "Transaction not found in response list"
    assert target["is_visible"] is is_visible, "Unexpected transaction visibility state"
    return True


def verify_error_response(response, request=None, **kwargs):
    data = response.json()
    assert "code" in data, "Missing code"
    assert "message" in data, "Missing message"
    assert "traceId" in data, "Missing traceId"
    assert "timestamp" in data, "Missing timestamp"
    assert "path" in data, "Missing path"
    return True


def verify_logout_response(response, request=None, **kwargs):
    data = response.json()
    assert data.get("ok") is True, "Logout must return ok=true"
    set_cookie = response.headers.get("set-cookie", "")
    assert "refresh_token=" in set_cookie, "Logout must touch refresh_token cookie"
    return True


def verify_block_response(response, request=None, **kwargs):
    data = response.json()
    assert "id" in data, "Missing id"
    assert "blocker_user_id" in data, "Missing blocker_user_id"
    assert "blocked_user_id" in data, "Missing blocked_user_id"
    assert "blocked_user" in data, "Missing blocked_user"
    assert "created_at" in data, "Missing created_at"
    blocked_user = data["blocked_user"]
    assert "id" in blocked_user, "Missing blocked_user.id"
    assert "first_name" in blocked_user, "Missing blocked_user.first_name"
    assert "last_name" in blocked_user, "Missing blocked_user.last_name"
    assert "age" in blocked_user, "Missing blocked_user.age"
    assert "gender" in blocked_user, "Missing blocked_user.gender"
    assert "photo_url" in blocked_user, "Missing blocked_user.photo_url"
    return True


def verify_block_list(response, request=None, **kwargs):
    data = response.json()
    assert "items" in data, "Missing items"
    assert "total" in data, "Missing total"
    assert "page" in data, "Missing page"
    assert "size" in data, "Missing size"
    assert isinstance(data["items"], list)
    for item in data["items"]:
        assert "id" in item, "Missing id in item"
        assert "blocker_user_id" in item, "Missing blocker_user_id in item"
        assert "blocked_user_id" in item, "Missing blocked_user_id in item"
        assert "blocked_user" in item, "Missing blocked_user in item"
    return True


def verify_action_history_list(response, request=None, **kwargs):
    data = response.json()
    assert "items" in data, "Missing items"
    assert "total" in data, "Missing total"
    assert "page" in data, "Missing page"
    assert "size" in data, "Missing size"
    assert isinstance(data["items"], list)
    for item in data["items"]:
        assert "id" in item, "Missing id in item"
        assert "action_type" in item, "Missing action_type in item"
        assert "direction" in item, "Missing direction in item"
        assert "created_at" in item, "Missing created_at in item"
        assert "user" in item, "Missing user in item"
        user = item["user"]
        assert "id" in user, "Missing id in user"
        assert "first_name" in user, "Missing first_name in user"
        assert "last_name" in user, "Missing last_name in user"
        assert "age" in user, "Missing age in user"
        assert "gender" in user, "Missing gender in user"
        assert "photo_url" in user, "Missing photo_url in user"
        assert "user_interests" in user, "Missing user_interests in user"
    return True


def verify_recommendation_response(response, request=None, **kwargs):
    data = response.json()
    assert "id" in data, "Missing recommendation id"
    assert "recommended_user_id" in data, "Missing recommended_user_id"
    assert "recommended_user" in data, "Missing recommended_user"
    assert "explanation_reasons" in data, "Missing explanation_reasons"
    assert "explanation_categories" in data, "Missing explanation_categories"
    assert "explanation" in data, "Missing explanation"
    user = data["recommended_user"]
    assert "id" in user, "Missing recommended_user.id"
    assert "first_name" in user, "Missing recommended_user.first_name"
    assert "last_name" in user, "Missing recommended_user.last_name"
    assert "age" in user, "Missing recommended_user.age"
    assert "gender" in user, "Missing recommended_user.gender"
    assert "photo_url" in user, "Missing recommended_user.photo_url"
    explanation = data["explanation"]
    assert "summary" in explanation, "Missing explanation.summary"
    assert "badges" in explanation, "Missing explanation.badges"
    assert "factors" in explanation, "Missing explanation.factors"
    return True


def verify_recommendation_user_changed(response, request=None, previous_user_id=None, **kwargs):
    data = response.json()
    assert "recommended_user_id" in data, "Missing recommended_user_id"
    assert data["recommended_user_id"] != previous_user_id, "Shown user must not be returned again"
    return True


def _coerce_int(value):
    if isinstance(value, int):
        return value
    return int(str(value))


def verify_experiment_metrics_delta(
    response,
    request=None,
    variant="ml",
    baseline_recommendation_requests=0,
    recommendation_requests_delta=0,
    baseline_candidate_loads=0,
    candidate_loads_delta=0,
    baseline_generated_recommendations=0,
    generated_recommendations_delta=0,
    baseline_shown_recommendations=0,
    shown_recommendations_delta=0,
    baseline_likes=0,
    likes_delta=0,
    baseline_matches=0,
    matches_delta=0,
    baseline_first_messages=0,
    first_messages_delta=0,
    baseline_blocks=0,
    blocks_delta=0,
    baseline_fallback_count=0,
    fallback_count_delta=0,
    **kwargs,
):
    data = response.json()
    target = next((item for item in data["variants"] if item["variant"] == variant), None)
    assert target is not None, f"Variant {variant} not found in metrics response"

    assert target["recommendation_requests"] == (
        _coerce_int(baseline_recommendation_requests) + _coerce_int(recommendation_requests_delta)
    )
    assert target["candidate_loads"] == (
        _coerce_int(baseline_candidate_loads) + _coerce_int(candidate_loads_delta)
    )
    assert target["generated_recommendations"] == (
        _coerce_int(baseline_generated_recommendations)
        + _coerce_int(generated_recommendations_delta)
    )
    assert target["shown_recommendations"] == (
        _coerce_int(baseline_shown_recommendations) + _coerce_int(shown_recommendations_delta)
    )
    assert target["likes"] == (_coerce_int(baseline_likes) + _coerce_int(likes_delta))
    assert target["matches"] == (_coerce_int(baseline_matches) + _coerce_int(matches_delta))
    assert target["first_messages"] == (
        _coerce_int(baseline_first_messages) + _coerce_int(first_messages_delta)
    )
    assert target["blocks"] == (_coerce_int(baseline_blocks) + _coerce_int(blocks_delta))
    assert target["fallback_count"] == (
        _coerce_int(baseline_fallback_count) + _coerce_int(fallback_count_delta)
    )
    return True
