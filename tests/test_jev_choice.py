import json
import unittest
from unittest.mock import Mock, patch

from jevclip.jev import MODEL, JevClient
from jevclip.subtitles import Cue
from experiments import jev_choice


class ChoiceTest(unittest.TestCase):
    def setUp(self):
        self.cues = [Cue(i, i + 1, f"line {i}") for i in range(10)]
        self.answer = {"type": "choice", "choice": "B", "confidence": 0.8}
        self.transport = Mock(return_value={"answers": {"boundary": self.answer}})
        self.client = JevClient(api_key="offline", transport=self.transport)

    def test_one_comparison_nominates_before_supplied_cue(self):
        result = jev_choice.nominate(self.cues, [7, 3], self.client)
        self.transport.assert_called_once()
        payload = self.transport.call_args.args[0]
        self.assertEqual(payload["model"], MODEL)
        self.assertEqual(list(payload["questions"]), ["boundary"])
        question = payload["questions"]["boundary"]
        self.assertEqual(question["type"], "choice")
        self.assertEqual(list(question["criteria"]), ["A", "B", "none"])
        self.assertEqual(json.loads(payload["state"])["B"]["before"][-1], "line 2")
        self.assertEqual(json.loads(payload["state"])["B"]["after"][0], "line 3")
        self.assertEqual(result, {"status": "nominated", "nominated_cue_index": 3,
                                  "choice": "B", "confidence": 0.8, "accepted": False})

    def test_none_abstains(self):
        self.answer["choice"] = "none"
        result = jev_choice.nominate(self.cues, [1, 2], self.client)
        self.assertEqual(result["status"], "abstained")
        self.assertIsNone(result["nominated_cue_index"])
        self.assertFalse(result["accepted"])

    def test_bad_answers_fail_closed(self):
        for raw in [None, {}, {"answers": []}, {"answers": {"boundary": None}}] + [
            {"answers": {"boundary": dict(self.answer, **change)}}
            for change in ({"choice": "E"}, {"choice": []}, {"type": "noul"},
                           {"confidence": True}, {"confidence": float("nan")},
                           {"confidence": 1.1}, {"confidence": "high"})
        ]:
            with self.subTest(raw=raw):
                self.transport.return_value = raw
                result = jev_choice.nominate(self.cues, [1, 2], self.client)
                self.assertEqual(result["status"], "malformed")
                self.assertIsNone(result["nominated_cue_index"])
                self.assertFalse(result["accepted"])

    def test_invalid_candidates_never_sent(self):
        for indices in ([], [1], [1, 2, 3, 4, 5, 6], [1, 1], [0, 1], [-1, 1],
                        [1, 10], [True, 2], [1, 2.5]):
            with self.subTest(indices=indices), self.assertRaises(ValueError):
                jev_choice.nominate(self.cues, indices, self.client)
        self.transport.assert_not_called()

    def test_five_local_windows_keep_only_nearest_text(self):
        self.cues[0].text = "x" * 5000 + "end"
        self.cues[1].text = "start" + "y" * 5000
        self.answer["choice"] = "E"
        result = jev_choice.nominate(self.cues, [1, 2, 3, 4, 9], self.client)
        self.assertEqual(result["nominated_cue_index"], 9)
        state = self.transport.call_args.args[0]["state"]
        self.assertNotIn("line 6", state)
        self.assertLess(len(state), 2500)
        window = json.loads(state)["A"]
        self.assertTrue(window["before"][-1].endswith("end"))
        self.assertTrue(window["after"][0].startswith("start"))

    @patch.object(JevClient, "_post", side_effect=AssertionError("unexpected network"))
    def test_cli_defaults_to_offline(self, post):
        with patch("builtins.print") as output:
            jev_choice.main(["1", "2"])
        result = json.loads(output.call_args.args[0])
        self.assertEqual(result["mode"], "offline")
        self.assertEqual(result["nominated_cue_index"], 2)
        post.assert_not_called()

    @patch.dict("os.environ", {"TYPESAFE_API_KEY": "dummy"})
    @patch.object(JevClient, "_post")
    def test_explicit_live_uses_client_with_mocked_post(self, post):
        post.return_value = {"answers": {"boundary": self.answer}}
        with patch("builtins.print") as output:
            jev_choice.main(["--live", "1", "2"])
        post.assert_called_once()
        self.assertEqual(json.loads(output.call_args.args[0])["mode"], "live")
