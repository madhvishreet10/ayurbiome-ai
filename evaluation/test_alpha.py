import io, json, os, sys, tempfile, time, unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "source/backend"))
import alpha_server as app
import snapshot_relay as relay
import acquire_uniprot


class Alpha(unittest.TestCase):
    def test_provider_and_budget(self):
        with (
            tempfile.TemporaryDirectory() as folder,
            patch.dict(
                os.environ,
                dict(
                    ALPHA_GPT="enabled",
                    ALPHA_GATEWAY_TOKEN="a" * 40,
                    AI_TOTAL_CALL_LIMIT="1",
                    AI_DAILY_CALL_LIMIT="1",
                    AI_USAGE_SQLITE=folder + "/test.sqlite",
                    OPENAI_API_KEY="fake",
                ),
                clear=True,
            ),
            patch("urllib.request.urlopen") as call,
        ):
            call.return_value = io.BytesIO(
                json.dumps(
                    dict(
                        status="completed",
                        output=[
                            dict(
                                type="message",
                                content=[dict(type="output_text", text="Dry [S1]")],
                            )
                        ],
                    )
                ).encode()
            )
            payload = dict(question="Explain Vata", ids=[0], language=0)
            auth = "Bearer " + "a" * 40
            self.assertIn("GPT off", app.study(payload, "")["mode"])
            call.assert_not_called()
            self.assertEqual(app.study(payload, auth)["answer"], "Dry [S1]")
            self.assertIn("unavailable", app.study(payload, auth)["mode"])
            call.assert_called_once()
            self.assertFalse(json.loads(call.call_args.args[0].data)["store"])
            with patch.object(app, "generate", return_value="Fake [S9]"):
                self.assertIn("unavailable", app.study(payload, auth)["mode"])

    def test_follow_up_requires_both_sources(self):
        auth = "Bearer " + "b" * 40
        question = dict(question="Compare it with Pitta", ids=[1, 0], language=0)
        with (
            patch.dict(
                os.environ,
                dict(
                    ALPHA_GPT="enabled",
                    ALPHA_GATEWAY_TOKEN="b" * 40,
                    AI_USAGE_SQLITE="/unused",
                ),
                clear=True,
            ),
            patch.object(app, "generate") as provider,
        ):
            provider.return_value = "Both are light [S1]"
            self.assertFalse(app.study(question, auth)["generated"])
            provider.return_value = "Both are light [S1] [S2]"
            self.assertTrue(app.study(question, auth)["generated"])
            prompt = provider.call_args.args[0]
            for loc in ("Ah.1.1.011a", "Ah.1.1.011c"):
                self.assertIn(loc, prompt)

    def test_language_fallback(self):
        with (
            patch.dict(
                os.environ,
                dict(
                    ALPHA_GPT="enabled",
                    ALPHA_GATEWAY_TOKEN="b" * 40,
                    AI_USAGE_SQLITE="/unused",
                ),
                clear=True,
            ),
            patch.object(app, "generate") as provider,
        ):
            for lang, bad, good in [
                (1, "वातः शुष्कः च चलः च अस्ति।", "वात रूखा और गतिशील है।"),
                (2, "Vata dry aur chalak hota hai.", "Vata dry aur mobile hota hai."),
            ]:
                payload = dict(question="Vata", ids=[0], language=lang)
                auth = "Bearer " + "b" * 40
                for text, accepted in [
                    (bad + " [S1]", False),
                    (good, False),
                    (good + " [S1]", True),
                ]:
                    provider.return_value = text
                    self.assertEqual(app.study(payload, auth)["generated"], accepted)

    def test_output_limit(self):
        for n in [15, 2049, True]:
            with self.assertRaises(ValueError):
                app.generate("Vata", max_output_tokens=n)

    def test_routes(self):
        with patch.object(app, "WINDOW", app.deque()):
            codes = []

            def request(path, body=b"{}", site="same-origin"):
                env = dict(
                    REQUEST_METHOD="POST",
                    PATH_INFO=path,
                    CONTENT_TYPE="application/json",
                    CONTENT_LENGTH=str(len(body)),
                    HTTP_SEC_FETCH_SITE=site,
                )
                env["wsgi.input"] = io.BytesIO(body)
                app.application(env, lambda s, h: codes.append(s[:3]))
                return codes[-1]

            self.assertEqual(request("/library.sqlite"), "404")
            self.assertEqual(request("/api/alpha", site="cross-site"), "403")
            for _ in range(60):
                self.assertEqual(
                    request("/api/alpha", b'{"ids":[-1],"language":0,"question":"a"}'),
                    "400",
                )
            self.assertEqual(request("/api/alpha"), "429")

    def test_relay(self):
        token = "x" * 40
        with (
            patch.dict(
                os.environ,
                dict(
                    RELAY_TOKEN=token,
                    RELAY_MANIFEST_SHA256="a" * 64,
                    RELAY_EXPIRES=str(int(time.time()) + 300),
                ),
            ),
            patch.object(relay, "transfer") as upload,
        ):
            env = dict(
                REQUEST_METHOD="POST",
                PATH_INFO="/snapshot",
                CONTENT_LENGTH="3",
                HTTP_X_MANIFEST_LENGTH="2",
            )
            env["wsgi.input"] = io.BytesIO(b"{}x")
            codes = []

            def start(status, headers):
                codes.append(status[:3])

            relay.application(env, start)
            env["HTTP_AUTHORIZATION"] = "Bearer " + token
            relay.application(env, start)
            self.assertEqual(codes, ["403", "400"])
            upload.assert_not_called()

    def test_uniprot(self):
        def opener(*args, **kwargs):
            f = io.BytesIO(
                b'{"primaryAccession":"P03956","organism":{"taxonId":9606,"scientificName":"Homo sapiens"},"entryType":"reviewed"}'
            )
            f.headers = {"X-UniProt-Release": "fixture"}
            return f

        row = acquire_uniprot.fetch("P03956", opener)
        self.assertEqual(row[4], "fixture")
        self.assertIn("creativecommons.org", row[8])
        with self.assertRaises(ValueError):
            acquire_uniprot.fetch("Q16236", opener)
