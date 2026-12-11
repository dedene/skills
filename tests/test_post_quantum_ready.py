import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[1]
SKILL = REPO / 'skills/post-quantum-ready'
FIXTURES = REPO / 'tests/fixtures/post_quantum_ready'
DETECT = SKILL / 'scripts/detect_stack.py'


def load_detect():
    spec = importlib.util.spec_from_file_location('detect_stack', DETECT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def find(components, name, kind=None):
    return [c for c in components if c['name'] == name and (kind is None or c['kind'] == kind)]


class DetectLockfileTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ds = load_detect()

    def run_on(self, *names):
        return self.ds.detect([(n, FIXTURES / n) for n in names])

    def test_ruby_lock_versions(self):
        comps = self.run_on('rails_app')['components']
        for name, version in [('rails', '8.1.4.1'), ('openssl', '3.3.2'), ('jwt', '2.10.3')]:
            [c] = find(comps, name, 'package')
            self.assertEqual(c['version'], version)
            self.assertEqual(c['ecosystem'], 'ruby')
            self.assertRegex(c['evidence'], r'^rails_app:Gemfile\.lock:\d+$')

    def test_runtime_pins(self):
        comps = self.run_on('rails_app', 'go_service', 'node_app')['components']
        self.assertEqual(find(comps, 'ruby', 'runtime')[0]['version'], '4.0.10')
        self.assertEqual(find(comps, 'go', 'runtime')[0]['version'], '1.23')
        node = {c['version'] for c in find(comps, 'node', 'runtime')}
        self.assertIn('22.12.0', node)

    def test_go_and_node_packages(self):
        comps = self.run_on('go_service', 'node_app')['components']
        self.assertEqual(find(comps, 'golang.org/x/crypto', 'package')[0]['version'], 'v0.31.0')
        self.assertEqual(find(comps, 'jose', 'package')[0]['version'], '5.9.6')
        self.assertEqual(find(comps, 'jsonwebtoken', 'package')[0]['version'], '9.0.2')

    def test_only_crypto_relevant_packages(self):
        comps = self.run_on('rails_app', 'go_service', 'node_app')['components']
        for name in ('kaminari', 'github.com/spf13/cobra', 'express'):
            self.assertEqual(find(comps, name), [], name)


if __name__ == '__main__':
    unittest.main()
