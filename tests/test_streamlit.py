import unittest,importlib.util
from pathlib import Path

@unittest.skipUnless(importlib.util.find_spec('streamlit'),'Streamlit is not installed')
class StreamlitSmokeTests(unittest.TestCase):
    def test_demo_and_question(self):
        from streamlit.testing.v1 import AppTest
        app=AppTest.from_file(str(Path(__file__).resolve().parents[1]/'app.py'),default_timeout=60).run()
        self.assertFalse(app.exception)
        next(b for b in app.button if b.label=='Load sample data').click().run()
        self.assertFalse(app.exception)
        app.text_area[0].set_value('top five products by revenue').run()
        next(b for b in app.button if b.label=='Run analysis').click().run()
        self.assertFalse(app.exception)
        self.assertEqual(app.session_state.latest['status'],'completed')
