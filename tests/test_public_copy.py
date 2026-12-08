import unittest
from pathlib import Path
class PublicCopyTests(unittest.TestCase):
    def test_attribution_and_no_defensive_footer(self):
        root=Path(__file__).resolve().parents[1]
        for name in ('README.md','web/workspace.html','web/report.html','demo/generate.py'):
            s=(root/name).read_text().lower()
            self.assertNotIn('not a world bank service',s)
            self.assertNotIn('not an official world bank service',s)
        html=(root/'web/workspace.html').read_text()
        self.assertIn('The World Bank',html)
        self.assertIn('Data terms and attribution',html)
        self.assertIn('docs/data-sources.md',(root/'README.md').read_text())
