from src.application.common.response_matching import matches_json_shape, validate_json_schema


class TestMatchesJsonShape:
    def test_flat_dict_matches(self):
        assert matches_json_shape({"id": 1, "name": "x"}, {"id": 9, "name": "bob"}) is True

    def test_nested_dict_matches(self):
        expected = {"id": 1, "user": {"name": "x", "active": True}}
        actual = {"id": 9, "user": {"name": "bob", "active": False}}
        assert matches_json_shape(expected, actual) is True

    def test_extra_keys_in_actual_are_allowed(self):
        assert matches_json_shape({"id": 1}, {"id": 9, "extra": "field"}) is True

    def test_missing_key_fails(self):
        assert matches_json_shape({"id": 1, "name": "x"}, {"id": 9}) is False

    def test_type_mismatch_fails(self):
        assert matches_json_shape({"id": 1}, {"id": "not-an-int"}) is False

    def test_nested_type_mismatch_fails(self):
        expected = {"user": {"active": True}}
        actual = {"user": {"active": "yes"}}
        assert matches_json_shape(expected, actual) is False

    def test_homogeneous_array_matches(self):
        assert matches_json_shape([{"id": 1}], [{"id": 1}, {"id": 2}, {"id": 3}]) is True

    def test_array_element_type_mismatch_fails(self):
        assert matches_json_shape([{"id": 1}], [{"id": 1}, {"id": "bad"}]) is False

    def test_empty_expected_array_accepts_any_array(self):
        assert matches_json_shape([], [1, "two", {"three": 3}]) is True

    def test_expected_array_actual_not_array_fails(self):
        assert matches_json_shape([1], {"not": "a list"}) is False

    def test_null_in_sample_is_a_wildcard(self):
        assert matches_json_shape({"maybe": None}, {"maybe": None}) is True
        assert matches_json_shape({"maybe": None}, {"maybe": 42}) is True
        assert matches_json_shape({"maybe": None}, {"maybe": "anything"}) is True

    def test_bool_is_not_confused_with_int(self):
        assert matches_json_shape({"flag": True}, {"flag": 1}) is False
        assert matches_json_shape({"flag": 1}, {"flag": True}) is False

    def test_actual_not_dict_fails(self):
        assert matches_json_shape({"id": 1}, "not a dict") is False

    def test_string_type_match(self):
        assert matches_json_shape({"name": "x"}, {"name": "anything"}) is True
        assert matches_json_shape({"name": "x"}, {"name": 123}) is False


class TestValidateJsonSchema:
    def test_valid_payload_returns_no_errors(self):
        schema = {"type": "object", "required": ["id"], "properties": {"id": {"type": "integer"}}}
        assert validate_json_schema(schema, {"id": 1}) == []

    def test_invalid_payload_returns_errors(self):
        schema = {"type": "object", "required": ["id"], "properties": {"id": {"type": "integer"}}}
        errors = validate_json_schema(schema, {"id": "not-an-int"})
        assert len(errors) > 0

    def test_missing_required_field_returns_errors(self):
        schema = {"type": "object", "required": ["id"]}
        errors = validate_json_schema(schema, {})
        assert len(errors) > 0
