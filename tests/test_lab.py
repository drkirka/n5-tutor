"""Offline checks. A stub reply tests the program, not the quality of a model."""
from collections import Counter
import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import N5_local as app
import N5_compare as compare
import card_study as study
import pilot


class DemoTests(unittest.TestCase):
    def test_pilot_recounts(self):
        actual = [(m, t, len(rs), sum(r["grade"]=="fix" for r in rs), p)
                  for m,t,rs,p in pilot.audit()]
        self.assertEqual(actual, [("plamo","translation",60,1,29),
                                  ("qwen","translation",60,13,21),
                                  ("qwen","tutoring",12,8,None)])

    def test_every_saved_translation_uses_the_same_request(self):
        saved = list(pilot.audit())[0][2]
        for row in saved:
            with self.subTest(case=row["case"]):
                with patch.object(app, "post", return_value=row["answer"]) as post:
                    out = app.ask("translation", row["question"])
                post.assert_called_once_with(*compare.build("plamo",row["task"],row["question"]))
                self.assertEqual(out["response"],row["answer"])

    def test_homophones_and_missing_word(self):
        with patch.object(app, "post", side_effect=AssertionError):
            for word in ("雨","飴"):
                self.assertIn(word, app.vocab("あめ"))
            self.assertIn("No match", app.vocab("zzzz"))
            self.assertIn("います", app.ask("grammar","exist")["response"])

    def test_control_tags(self):
        with self.assertRaises(ValueError):
            app.ask("translation","Hello <|plamo:tag|>")

    def test_age_warning_does_not_replace_text(self):
        with patch.object(app,"post",return_value="My sister runs."):
            out = app.ask("translation","姉は走ります。")
        self.assertEqual(out["response"],"My sister runs.")
        self.assertTrue(out["notes"])

    def test_study_inputs(self):
        rows = study.questions()
        self.assertEqual(Counter(r["topic"] for r in rows),{t:2 for t in app.GRAMMAR})
        self.assertTrue({c["source"] for c in compare.cases(True)}.isdisjoint(
                        {r["question"] for r in rows}))
        for r in rows:
            a = study.payload(r, "plain")
            b = study.payload(r, "card")
            self.assertNotIn(r["check"],str(a))
            self.assertNotIn(r["check"],str(b))
            self.assertEqual(b["messages"][0]["content"],
                             a["messages"][0]["content"]+"\n\nStudy note\n"+app.GRAMMAR[r["topic"]][2])
            b["messages"][0] = a["messages"][0]
            self.assertEqual(a,b)

    def test_final_is_separate(self):
        rows = study.questions(study.DEV.with_name("final.tsv"))
        self.assertEqual(Counter(r["topic"] for r in rows),{t:3 for t in app.GRAMMAR})
        seen = {c["source"] for c in compare.cases(True)}
        seen.update(r["question"] for r in study.questions())
        self.assertTrue({r["question"] for r in rows}.isdisjoint(seen))

    def test_study_with_stub(self):
        def fake(endpoint, body=None, **kwargs):
            if endpoint == "tags":
                return {"models":[{"name":app.QWEN, "digest":"dummy"}]}
            if endpoint == "ps":
                return {"models":[]}
            return {"message":{"content":"mock </script><script>1</script>"}, "done_reason":"stop"}

        with tempfile.TemporaryDirectory() as temp, patch.object(compare, "request",side_effect=fake):
            with contextlib.redirect_stdout(io.StringIO()):
                run = study.run(parent=Path(temp))
            data = json.loads((run/"answers.json").read_text(encoding="utf-8"))
            self.assertEqual(data["status"],"complete")
            self.assertEqual(len(data["cases"]),16)
            self.assertEqual(sum(r["generation_order"][0]=="card" for r in data["cases"]),8)
            self.assertTrue(all({a["model"] for a in r["answers"]}=={"plain","card"}
                                for r in data["cases"]))
            self.assertNotIn("mock </script>",(run/"review.html").read_text(encoding="utf-8"))
