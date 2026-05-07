import unittest

from scripts.orchestrate import extract_handoff


class ExtractHandoffTests(unittest.TestCase):
    def test_extracts_handoff_with_nested_payload(self):
        text = (
            'prefix {"type":"handoff_request","target_agent":"model-builder",'
            '"payload":{"event":"Build DCF for ABC","context_ref":"deck/42"}} suffix'
        )

        self.assertEqual(
            extract_handoff(text),
            {
                "target_agent": "model-builder",
                "payload": {"event": "Build DCF for ABC", "context_ref": "deck/42"},
            },
        )

    def test_extracts_handoff_when_event_contains_braces(self):
        text = (
            'out {"type":"handoff_request","target_agent":"gl-reconciler",'
            '"payload":{"event":"Trace {cash} break"}}'
        )

        self.assertEqual(
            extract_handoff(text),
            {
                "target_agent": "gl-reconciler",
                "payload": {"event": "Trace {cash} break"},
            },
        )

    def test_skips_invalid_json_before_valid_handoff(self):
        text = (
            'ignore {not json} then {"type":"handoff_request",'
            '"target_agent":"month-end-closer",'
            '"payload":{"event":"Fold verified breaks into close commentary"}}'
        )

        self.assertEqual(
            extract_handoff(text),
            {
                "target_agent": "month-end-closer",
                "payload": {"event": "Fold verified breaks into close commentary"},
            },
        )

    def test_rejects_unallowlisted_target(self):
        text = (
            '{"type":"handoff_request","target_agent":"unknown",'
            '"payload":{"event":"Do work"}}'
        )

        self.assertIsNone(extract_handoff(text))

    def test_rejects_payload_with_extra_fields(self):
        text = (
            '{"type":"handoff_request","target_agent":"model-builder",'
            '"payload":{"event":"Do work","unsafe":"extra"}}'
        )

        self.assertIsNone(extract_handoff(text))

    def test_rejects_null_context_ref(self):
        text = (
            '{"type":"handoff_request","target_agent":"model-builder",'
            '"payload":{"event":"Do work","context_ref":null}}'
        )

        self.assertIsNone(extract_handoff(text))


if __name__ == "__main__":
    unittest.main()
