import unittest,time,importlib.util

@unittest.skipUnless(importlib.util.find_spec('tkinter'),'Tkinter is unavailable')
class DesktopSmokeTests(unittest.TestCase):
    def test_real_desktop_demo_and_analysis(self):
        import tkinter as tk
        from desktop_app import Desktop
        try: root=tk.Tk()
        except tk.TclError as e: self.skipTest('No graphical desktop is available: '+str(e)[:120])
        root.withdraw()
        try:
            ui=Desktop(root);ui.load(None);self.assertEqual(len(ui.ds.data),170)
            ui.question.delete('1.0','end');ui.question.insert('1.0','Revenue for France only');ui.ask()
            end=time.monotonic()+15
            while ui.busy and time.monotonic()<end:root.update();time.sleep(.025)
            self.assertFalse(ui.busy);self.assertEqual(ui.latest['status'],'completed');self.assertEqual(ui.latest['results'][0]['meta']['selected_value'],1603);self.assertGreater(len(ui.result_tabs.tabs()),1)
        finally:root.destroy()
