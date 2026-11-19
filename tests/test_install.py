import json
import os
import stat
from pathlib import Path
import tempfile
import unittest

import install


class InstallerTests(unittest.TestCase):
    def test_explicit_model_reset_preserves_later_settings_on_uninstall(self):
        config = self.home / 'config.toml'
        original = 'model = "original"\nmodel_reasoning_effort = "medium"\n'
        config.write_text(original)
        self.assertEqual(self.run_cli('install'), 0)
        edited = 'model_reasoning_effort = "high"\n[agents]\nmax_threads = 7\n'
        config.write_text(edited)
        self.assertEqual(self.run_cli('install'), 1)
        self.assertEqual(config.read_text(), edited)
        self.assertEqual(self.run_cli('install', 'global', '--reset-model'), 0)
        self.assertIn('model = "gpt-6.2-astra"', config.read_text())
        self.assertIn('model_reasoning_effort = "low"', config.read_text())
        self.assertEqual(self.run_cli('uninstall'), 0)
        self.assertEqual(config.read_text(), edited)

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name) / 'home'
        self.workspace = Path(self.temp.name) / 'workspace'
        self.home.mkdir()
        self.workspace.mkdir()

    def run_cli(self, command, scope='global', *extra):
        return install.main([command, '--scope', scope, '--codex-home', str(self.home), '--workspace', str(self.workspace), *extra])

    def test_global_round_trip_and_idempotence(self):
        (self.home / 'AGENTS.md').write_text('user rules\n')
        original_config = 'sandbox_mode = "workspace-write"\nmodel = "old"\n[agents]\nmax_threads = 12\n'
        (self.home / 'config.toml').write_text(original_config)
        self.assertEqual(self.run_cli('install'), 0)
        first = (self.home / 'AGENTS.md').read_bytes()
        self.assertEqual(self.run_cli('install'), 0)
        self.assertEqual((self.home / 'AGENTS.md').read_bytes(), first)
        self.assertIn('max_threads = 12', (self.home / 'config.toml').read_text())
        self.assertIn('model = "gpt-6.2-astra"', (self.home / 'config.toml').read_text())
        with (self.home / 'AGENTS.md').open('a') as f:
            f.write('later rule\n')
        self.assertEqual(self.run_cli('uninstall'), 0)
        self.assertIn('later rule', (self.home / 'AGENTS.md').read_text())
        self.assertNotIn(install.BEGIN, (self.home / 'AGENTS.md').read_text())
        self.assertEqual((self.home / 'config.toml').read_text(), original_config)
        self.assertFalse((self.home / 'skills/ultra-optimized/SKILL.md').exists())

    def test_agent_exact_unrelated_bytes_and_config_later_setting(self):
        original = b'  custom text  \n\n'
        (self.home / 'AGENTS.md').write_bytes(original)
        self.assertEqual(self.run_cli('install'), 0)
        with (self.home / 'AGENTS.md').open('ab') as f:
            f.write(b'added after install\n')
        with (self.home / 'config.toml').open('a') as f:
            f.write('sandbox_mode = "read-only"\n')
        self.assertEqual(self.run_cli('uninstall'), 0)
        self.assertEqual((self.home / 'AGENTS.md').read_bytes(), original + b'added after install\n')
        self.assertEqual((self.home / 'config.toml').read_text(), 'sandbox_mode = "read-only"\n')

    def test_empty_files_and_modes_survive_reinstall(self):
        agent = self.home / 'AGENTS.md'
        config = self.home / 'config.toml'
        agent.write_bytes(b'')
        config.write_bytes(b'')
        os.chmod(agent, 0o600)
        os.chmod(config, 0o640)
        self.assertEqual(self.run_cli('install'), 0)
        self.assertEqual(self.run_cli('install'), 0)
        self.assertEqual(self.run_cli('uninstall'), 0)
        self.assertEqual(agent.read_bytes(), b'')
        self.assertEqual(config.read_bytes(), b'')
        self.assertEqual(stat.S_IMODE(agent.stat().st_mode), 0o600)
        self.assertEqual(stat.S_IMODE(config.stat().st_mode), 0o640)

    def test_private_state_and_later_shared_mode(self):
        agent = self.home / 'AGENTS.md'
        config = self.home / 'config.toml'
        agent.write_text('shared\n')
        config.write_text('sandbox_mode = "read-only"\n')
        self.assertEqual(self.run_cli('install'), 0)
        state = self.home / '.ultra-optimized-install.json'
        lock = self.home / '.ultra-optimized-install.json.lock'
        self.assertEqual(stat.S_IMODE(state.stat().st_mode), 0o600)
        self.assertEqual(stat.S_IMODE(lock.stat().st_mode), 0o600)
        os.chmod(agent, 0o640)
        os.chmod(config, 0o640)
        self.assertEqual(self.run_cli('uninstall'), 0)
        self.assertEqual(stat.S_IMODE(agent.stat().st_mode), 0o640)
        self.assertEqual(stat.S_IMODE(config.stat().st_mode), 0o640)

    def test_manifest_traversal_refused(self):
        self.assertEqual(self.run_cli('install'), 0)
        state_path = self.home / '.ultra-optimized-install.json'
        state = json.loads(state_path.read_text())
        item = state['files'].pop(next(iter(state['files'])))
        state['files'][str(self.home / 'skills/ultra-optimized/../escaped')] = item
        state_path.write_text(json.dumps(state))
        self.assertEqual(self.run_cli('uninstall'), 1)

    def test_workspace_override_keep_model(self):
        (self.workspace / 'AGENTS.override.md').write_text('override\n')
        (self.workspace / '.codex').mkdir()
        (self.workspace / '.codex/config.toml').write_text('model = "mine"\n')
        self.assertEqual(self.run_cli('install', 'workspace', '--keep-model'), 0)
        self.assertFalse((self.workspace / 'AGENTS.md').exists())
        self.assertIn(install.BEGIN, (self.workspace / 'AGENTS.override.md').read_text())
        self.assertEqual((self.workspace / '.codex/config.toml').read_text(), 'model = "mine"\n')
        self.assertTrue((self.workspace / '.agents/skills/ultra-optimized/SKILL.md').exists())
        self.assertEqual(self.run_cli('uninstall', 'workspace'), 0)
        self.assertEqual((self.workspace / 'AGENTS.override.md').read_text().strip(), 'override')

    def test_collision_refuses_without_partial_install(self):
        path = self.home / 'agents/ultra-builder.toml'
        path.parent.mkdir()
        path.write_text('private')
        self.assertEqual(self.run_cli('install'), 1)
        self.assertFalse((self.home / '.ultra-optimized-install.json').exists())
        self.assertFalse((self.home / 'AGENTS.md').exists())
        self.assertEqual(path.read_text(), 'private')

    def test_drift_refuses_uninstall(self):
        self.assertEqual(self.run_cli('install'), 0)
        path = self.home / 'skills/ultra-optimized/SKILL.md'
        path.write_text('changed')
        self.assertEqual(self.run_cli('uninstall'), 1)
        self.assertTrue((self.home / '.ultra-optimized-install.json').exists())


if __name__ == '__main__':
    unittest.main()
