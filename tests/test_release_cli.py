import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


class ReleaseCLI(unittest.TestCase):
    def test_word_commands(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'request.json'
            word = dict(start=0, end=90, text='Example.')
            request: dict = dict(schema='word-plan-v1', segments=[dict(word, words=[word])])
            path.write_text(json.dumps(request))
            def run(cmd):
                return json.loads(subprocess.check_output([sys.executable, '-c', 'from jevclip.cli import main; raise SystemExit(main())', cmd, str(path)]))
            info = run('word-auto')
            self.assertEqual(info['requests'], 1)
            request['scores'] = dict(grid_sha256=info['grid_sha256'], spans=[[0, 1, 1]], joins=[])
            path.write_text(json.dumps(request))
            self.assertEqual(run('word-plan')['cuts'], [])
