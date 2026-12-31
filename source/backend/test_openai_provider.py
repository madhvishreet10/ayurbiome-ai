import io
import json
import unittest
from unittest.mock import patch
import openai_provider as provider

class Response(io.BytesIO):
    pass

class ProviderTests(unittest.TestCase):
    def setUp(self):
        self.env = patch.dict("os.environ", {"OPENAI_API_KEY":"fake-test-key","OPENAI_MODEL":"test-model","OPENAI_TEST_CALL_LIMIT":"1"}, clear=True)
        self.env.start()
        self.addCleanup(self.env.stop)
        provider._calls = 0

    def test_request_and_response(self):
        def opener(req, timeout):
            self.assertEqual(req.full_url,"https://api.openai.com/v1/responses")
            self.assertEqual(req.get_header("Authorization"),"Bearer fake-test-key")
            data = json.loads(req.data)
            self.assertFalse(data["store"])
            self.assertEqual(data["max_output_tokens"],2048)
            return Response(json.dumps({"status":"completed","output":[{"type":"message","content":[{"type":"output_text","text":"Answer [S1]."}]}]}).encode())
        self.assertEqual(provider.generate("test",opener=opener),"Answer [S1].")
        with self.assertRaises(RuntimeError):
            provider.generate("test",opener=opener)

    def test_disabled(self):
        with patch.dict("os.environ", {"OPENAI_TEST_CALL_LIMIT":"0"}):
            with self.assertRaises(RuntimeError):
                provider.generate("test",opener=lambda *a,**k:self.fail("Network call"))

    def test_oversized(self):
        with self.assertRaises(ValueError):
            provider.generate("x"*60001,opener=lambda *a,**k:self.fail("Network call"))

    def test_incomplete(self):
        with self.assertRaises(RuntimeError):
            provider.generate("test",opener=lambda *a,**k:Response(b'{"status":"incomplete"}'))

if __name__ == "__main__":
    unittest.main()
