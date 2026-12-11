import importlib.util
import json
import os
import re
import shutil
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


class DetectInfraTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ds = load_detect()
        cls.app = cls.ds.detect([('app', FIXTURES / 'rails_app'), ('charts', FIXTURES / 'charts_repo')])

    def test_dockerfile_arg_resolution(self):
        images = {c['name']: c for c in self.app['components'] if c['kind'] == 'base-image'}
        self.assertIn('ruby:4.0.10-slim-trixie', images)
        self.assertIn('debian:trixie', images['ruby:4.0.10-slim-trixie']['flags'])
        self.assertIn('debian:bookworm', images['openresty/openresty:1.27.1.2-bookworm']['flags'])
        self.assertNotIn('base', images)
        self.assertRegex(images['ruby:4.0.10-slim-trixie']['evidence'], r'^app:Dockerfile:3$')

    def test_unresolved_arg(self):
        [img] = [c for c in self.app['components'] if c['kind'] == 'base-image' and c['name'] == '${NOPE}']
        self.assertIsNone(img['version'])
        self.assertIn('unresolved', img['flags'])

    def test_pinned_groups_flagged(self):
        result = self.ds.detect([('app', FIXTURES / 'rails_app'), ('node', FIXTURES / 'node_app'),
                                 ('go', FIXTURES / 'go_service')])
        by_ev = {s['evidence']: s for s in result['tls_settings']}
        self.assertIn('classical-only', by_ev['app:config/nginx.conf:4']['flags'])
        self.assertIn('default-keyword', by_ev['node:server.js:2']['flags'])
        self.assertIn('classical-only', by_ev['go:main.go:5']['flags'])

    def test_key_material_label_only(self):
        self.assertIn({'evidence': 'app:keys/server.key', 'label': 'PRIVATE KEY'}, self.app['key_material'])
        body = 'RklYVFVSRS1OT1QtQS1SRUFMLUtFWS1kby1ub3QtcHJpbnQtdGhpcy1ib2R5'
        self.assertNotIn(body, json.dumps(self.app))
        self.assertNotIn(body, self.ds.render_markdown(self.app))

    def test_multi_root(self):
        comps = self.app['components']
        [caddy] = [c for c in comps if c['kind'] == 'tls-terminator' and c['name'] == 'caddy']
        self.assertTrue(caddy['evidence'].startswith('charts:Caddyfile'))
        self.assertTrue(any(c['kind'] == 'iac' and c['name'] == 'k8s:Ingress'
                            and c['evidence'] == 'charts:templates/ingress.yaml:2' for c in comps))
        self.assertTrue(all(c['evidence'].split(':')[0] in ('app', 'charts') for c in comps))

    def test_probes_and_targets(self):
        commands = [p['command'] for p in self.app['probes']]
        self.assertIn("docker run --rm ruby:4.0.10-slim-trixie ruby -ropenssl -e "
                      "'puts OpenSSL::OPENSSL_LIBRARY_VERSION'", commands)
        self.assertTrue(any('openresty' in t and '1.27.1.2' in t for t in self.app['research_targets']))

    def test_no_research_noise(self):
        targets = '\n'.join(self.app['research_targets'])
        self.assertNotIn('bcrypt', targets)
        self.assertNotIn('${NOPE}', targets)
        self.assertNotIn('1.27.1.2-bookworm 1.27.1.2-bookworm', targets)
        [bcrypt] = find(self.app['components'], 'bcrypt', 'package')
        self.assertIn('not-quantum-relevant', bcrypt['flags'])

    def test_research_targets_deduplicated(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'Dockerfile').write_text('FROM ruby:4.0.10-trixie AS a\nFROM ruby:4.0.10-trixie AS b\n')
            targets = self.ds.detect([('r', root)])['research_targets']
            self.assertEqual(len(targets), 1)
            self.assertIn('r:Dockerfile:1', targets[0])

    def test_skips_nested_repos_and_agent_dirs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'Dockerfile').write_text('FROM ruby:4.0.10-trixie\n')
            for nested in ('.claude/worktrees/agent-1', 'sub/other-repo'):
                (root / nested).mkdir(parents=True)
                (root / nested / '.git').write_text('gitdir: elsewhere\n')
                (root / nested / 'Dockerfile').write_text('FROM ruby:3.3-bookworm\n')
            names = [c['name'] for c in self.ds.detect([('r', root)])['components']]
            self.assertEqual(names, ['ruby:4.0.10-trixie'])

    def test_ruby_ssl_version_false_positives_and_test_flag(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'spec').mkdir()
            (root / 'lib.rb').write_text('opts[:ssl_version] = nil\nhttp.ssl_version = ssl\n')
            (root / 'spec' / 'x_spec.rb').write_text('http.ssl_version = :SSLv3\n')
            settings = self.ds.detect([('r', root)])['tls_settings']
            self.assertEqual([s['evidence'] for s in settings], ['r:spec/x_spec.rb:1'])
            self.assertEqual(settings[0]['flags'], ['legacy-protocol', 'test-code'])

    def test_output_capped(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for i in range(300):
                svc = root / f'svc{i}'
                svc.mkdir()
                (svc / 'Dockerfile').write_text(f'FROM alpine:3.{i}\n')
            md = self.ds.render_markdown(self.ds.detect([('mono', root)]))
            components = md.split('## TLS settings')[0]
            self.assertLessEqual(sum('alpine:3.' in line for line in components.splitlines()), 40)
            self.assertIn('260 more', components)
            for section in md.split('\n## ')[1:]:
                self.assertLessEqual(section.count('\n|') + section.count('\n- '), 40 + 3, section[:40])

    def detect_tmp(self, files):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        for rel, content in files.items():
            (root / rel).parent.mkdir(parents=True, exist_ok=True)
            (root / rel).write_bytes(content if isinstance(content, bytes) else content.encode())
        return root, self.ds.detect([('r', root)])

    def test_secret_files_without_pem_header(self):
        _, result = self.detect_tmp({
            'config/master.key': 'CANARY-abc\n',
            'deploy/github_deploy': '-----BEGIN OPENSSH PRIVATE KEY-----\nQk9EWQ==\n-----END OPENSSH PRIVATE KEY-----\n',
            'config/app.conf': 'tls_key = """\n-----BEGIN EC PRIVATE KEY-----\nQk9EWQ==\n-----END EC PRIVATE KEY-----\n"""\n',
        })
        found = {k['evidence']: k['label'] for k in result['key_material']}
        self.assertEqual(found['r:config/master.key'], 'no PEM header (treat as secret)')
        self.assertEqual(found['r:deploy/github_deploy'], 'OPENSSH PRIVATE KEY')
        self.assertEqual(found['r:config/app.conf:2'], 'EC PRIVATE KEY')
        self.assertNotIn('CANARY-abc', json.dumps(result))
        self.assertNotIn('Qk9EWQ', json.dumps(result))

    def test_fixture_master_key_reported(self):
        self.assertIn({'evidence': 'app:config/master.key', 'label': 'no PEM header (treat as secret)'},
                      self.app['key_material'])

    def test_multiline_group_lists(self):
        _, result = self.detect_tmp({
            'main.go': 'var c = &tls.Config{\n\tCurvePreferences: []tls.CurveID{\n\t\ttls.X25519,\n\t\ttls.CurveP256,\n\t},\n}\n',
            'traefik.yml': 'tls:\n  options:\n    default:\n      curvePreferences:\n        - CurveP521\n        - CurveP384\n',
        })
        by_ev = {s['evidence']: s for s in result['tls_settings']}
        self.assertIn('classical-only', by_ev['r:main.go:2']['flags'])
        self.assertIn('X25519', by_ev['r:main.go:2']['value'])
        self.assertIn('classical-only', by_ev['r:traefik.yml:4']['flags'])
        self.assertIn('CurveP384', by_ev['r:traefik.yml:4']['value'])

    def test_group_flag_edge_cases(self):
        _, result = self.detect_tmp({
            'a.conf': 'ssl_conf_command Groups x25519:default;\nssl_ecdh_curve X25519MLKEM768;\n',
            'b.go': 'var c = tls.Config{CurvePreferences: []tls.CurveID{tls.X25519MLKEM768, tls.X25519}}\n',
        })
        by_ev = {s['evidence']: s['flags'] for s in result['tls_settings']}
        self.assertIn('default-keyword', by_ev['r:a.conf:1'])
        self.assertIn('no-classical-fallback', by_ev['r:a.conf:2'])
        self.assertEqual(by_ev['r:b.go:1'], ['pq-group'])

    def test_binary_and_symlink_skips_counted(self):
        root, _ = self.detect_tmp({'Dockerfile': b'FROM alpine:3.22\n\x00\x01binary'})
        (root / 'loop').symlink_to(root)
        (root / 'link.conf').symlink_to(root / 'Dockerfile')
        skipped = self.ds.detect([('r', root)])['skipped']
        self.assertEqual(skipped['binary'], 1)
        self.assertEqual(skipped['symlink'], 2)

    def test_stage_alias_not_reported(self):
        _, result = self.detect_tmp({'Dockerfile': 'FROM golang:1.27 AS build\nFROM build AS test\nFROM gcr.io/distroless/static\n'})
        names = [c['name'] for c in result['components'] if c['kind'] == 'base-image']
        self.assertEqual(names, ['golang:1.27', 'gcr.io/distroless/static'])

    def test_cli_markdown_runs(self):
        out = subprocess.run([sys.executable, '-I', str(DETECT), str(FIXTURES / 'rails_app'),
                              '--related', str(FIXTURES / 'charts_repo'), '--format', 'markdown'],
                             capture_output=True, text=True, check=True).stdout
        for heading in ('## Components', '## TLS settings', '## Key material', '## Probes',
                        '## Research targets'):
            self.assertIn(heading, out)


CHECK_TLS = SKILL / 'scripts/check_tls.sh'


class CheckTlsTests(unittest.TestCase):
    def run_script(self, *args):
        return subprocess.run(['bash', str(CHECK_TLS), *args], capture_output=True, text=True, timeout=30)

    def test_check_tls_syntax(self):
        self.assertEqual(subprocess.run(['bash', '-n', str(CHECK_TLS)]).returncode, 0)

    @unittest.skipUnless(shutil.which('shellcheck'), 'shellcheck not installed')
    def test_check_tls_shellcheck(self):
        result = subprocess.run(['shellcheck', str(CHECK_TLS)], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout)

    def test_check_tls_usage_exit_2(self):
        self.assertEqual(self.run_script().returncode, 2)

    def test_check_tls_rejects_bad_starttls(self):
        result = self.run_script('db.example.test', '--starttls', 'foo')
        self.assertEqual(result.returncode, 2)
        self.assertIn('starttls', result.stderr.lower())

    def test_check_tls_rejects_bad_profile(self):
        self.assertEqual(self.run_script('example.test', '--profile', 'nope').returncode, 2)


RECIPE_HEADINGS = ['## Detect', '## Measure', '## Primary sources', '## Crypto-use grep patterns',
                   '## Known pitfalls', '## Safe change patterns', '## Stable facts']


class SkillPackageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = (SKILL / 'SKILL.md').read_text()
        _, cls.frontmatter, cls.body = cls.text.split('---', 2)

    def test_skill_frontmatter(self):
        fields = dict(line.split(':', 1) for line in self.frontmatter.strip().splitlines())
        self.assertEqual(fields['name'].strip(), 'post-quantum-ready')
        self.assertLessEqual(len(fields['description'].strip()), 1024)

    def test_skill_size(self):
        self.assertLess(len(self.body.splitlines()), 500)

    def test_referenced_files_exist(self):
        refs = set(re.findall(r'`((?:references|scripts)/[\w./<>-]+)`', self.text))
        self.assertGreater(len(refs), 10)
        for ref in refs:
            if '<' in ref:
                continue
            self.assertTrue((SKILL / ref).exists(), ref)

    def test_every_reference_is_reachable(self):
        mentioned = self.text
        for path in (SKILL / 'references').rglob('*.md'):
            rel = path.relative_to(SKILL).as_posix()
            folder = rel.rsplit('/', 1)[0] + '/'
            self.assertTrue(rel in mentioned or folder + '<' in mentioned, rel)

    def test_scripts_executable(self):
        for script in (SKILL / 'scripts').iterdir():
            self.assertTrue(os.access(script, os.X_OK), script)

    def test_recipes_have_sections(self):
        for path in list((SKILL / 'references/stacks').glob('*.md')) + list((SKILL / 'references/infra').glob('*.md')):
            headings = [l.strip() for l in path.read_text().splitlines() if l.startswith('## ')]
            self.assertEqual(headings, RECIPE_HEADINGS, path.name)

    def test_no_forbidden_claims(self):
        for path in SKILL.rglob('*.md'):
            for line in path.read_text().splitlines():
                lowered = line.lower()
                if 'quantum-proof' in lowered:
                    self.assertRegex(lowered, r'never|not |don.t|avoid', f'{path.name}: {line}')
                self.assertNotRegex(lowered, r'only (the )?112-bit', f'{path.name}: {line}')

    def test_openai_agent_metadata(self):
        meta = (SKILL / 'agents/openai.yaml').read_text()
        self.assertIn('display_name: "Post-Quantum Ready"', meta)
        self.assertIn('$post-quantum-ready', meta)


if __name__ == '__main__':
    unittest.main()
