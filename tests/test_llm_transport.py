"""Gemini REST contract and privacy-safe fallback tests without live credentials."""
import io
import json
import unittest
from unittest.mock import patch
from urllib.error import HTTPError, URLError

from agent import run
from llm import GeminiClient
from retail import demo_dataset


class GeminiTransportTests(unittest.TestCase):
    def test_rest_header_and_response(self):
        fake={'candidates':[{'content':{'parts':[{'text':'private analysis','thought':True},{'text':'OK'}]}}]}
        with patch('llm.urlopen',return_value=io.BytesIO(json.dumps(fake).encode())) as mocked:
            self.assertEqual(GeminiClient('unit-test-key','gemini-2.5-flash')._ask_rest('Test'),'OK')
            req=mocked.call_args.args[0]
            self.assertEqual(req.full_url,'https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent')
            self.assertEqual(req.get_header('X-goog-api-key'),'unit-test-key')
            self.assertNotIn('unit-test-key',req.full_url)
            self.assertNotIn(b'unit-test-key',req.data)

    def test_http_error_redacted(self):
        error=HTTPError('https://generativelanguage.googleapis.com',403,'Forbidden',{},io.BytesIO(b'sensitive provider response'))
        with patch('llm.urlopen',side_effect=error):
            with self.assertRaisesRegex(RuntimeError,'^Gemini API returned HTTP 403$'):
                GeminiClient('unit-test-key')._ask_rest('Test')

    def test_network_failure_retains_local_analysis(self):
        with patch.object(GeminiClient,'_ask',side_effect=URLError(PermissionError('blocked'))):
            response=run(demo_dataset(),'Revenue for France only',key='unit-test-key',use_gemini=True,force_local=True)
            self.assertEqual(response['status'],'completed')
            self.assertEqual(response['results'][0]['meta']['selected_value'],1603)
            self.assertEqual(response['mode'],'local fallback')
            self.assertNotIn('unit-test-key',json.dumps(response))
