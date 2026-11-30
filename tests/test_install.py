import contextlib
import io
import json
import os
import stat
from pathlib import Path
import tempfile
import tomllib
import unittest
from unittest import mock

import install


class InstallerTests(unittest.TestCase):
    def test_fresh_default_is_free_and_keeps_client_defaults(self):
        self.assertEqual(self.run_cli('install', 'workspace'), 0)
        self.assertEqual(self.run_cli('install', 'workspace'), 0)
        self.assertEqual(self.status('workspace')['mode'], 'free')
        self.assertFalse((self.workspace / '.codex/config.toml').exists())
        self.assertFalse((self.workspace / '.codex/agents/taskflow-qa.toml').exists())
        self.assertEqual(self.run_cli('uninstall', 'workspace'), 0)

    def test_native_plans_and_scopes_without_selector_or_model_pin(self):
        self.workspace = self.workspace / "project's work"
        self.workspace.mkdir()
        for scope in ('workspace', 'global'):
            for plan in ('free', 'plus', 'pro'):
                with self.subTest(scope=scope, plan=plan):
                    self.assertEqual(self.run_cli('install', scope, '--mode', plan), 0)
                    status = self.status(scope)
                    self.assertEqual(status['managed_file_drift'], [])
                    self.assertTrue(status['native_policy_ready_at_scope'])
                    self.assertTrue(status['native_skill_intact'])
                    self.assertTrue(status['review_tool_ready'])
                    self.assertEqual(status['qa_profile_ready'], plan != 'free')
                    self.assertFalse(status['adaptive_router_ready'])
                    self.assertIsNone(status['selector_path'])
                    base = Path(status['base'])
                    skill = base / ('skills' if scope == 'global' else '.agents/skills') / install.SKILL_NAME
                    review = skill / 'scripts/review.py'
                    self.assertTrue(review.is_file())
                    policy = (base / 'AGENTS.md').read_text()
                    self.assertIn(f'## {plan.capitalize()} plan', policy)
                    self.assertNotIn('selector.py', policy)
                    config_dir = base if scope == 'global' else base / '.codex'
                    self.assertFalse((config_dir / 'config.toml').exists())
                    self.assertEqual(self.run_cli('uninstall', scope), 0)
                    self.assertFalse(review.exists())
                    self.assertFalse((base / 'AGENTS.md').exists())

    def test_legacy_paid_migration_retires_selector_and_preserves_unmanaged_evidence(self):
        agent = self.home / 'AGENTS.md'
        config = self.home / 'config.toml'
        skill = self.home / 'skills/ultra-optimized'
        selector = skill / 'scripts/selector.py'
        selector.parent.mkdir(parents=True)
        evidence = selector.with_name('private.json')
        evidence.write_bytes(b'[]')
        selector.write_bytes(b'legacy selector')
        legacy_skill = skill / 'SKILL.md'
        legacy_skill.write_bytes(b'legacy skill')
        legacy_role = self.home / 'agents/ultra-qa.toml'
        legacy_role.parent.mkdir()
        legacy_role.write_bytes(b'legacy role')
        managed = (selector, legacy_skill, legacy_role)
        suffix = install.LEGACY_BEGIN + '\nlegacy route\n' + install.LEGACY_END + '\n'
        agent.write_text('my rule\n' + suffix)
        config.write_text('model = "gpt-6.2-astra"\nmodel_reasoning_effort = "medium"\n')
        state = {
            'scope': 'global', 'version': '1.4.0', 'base': str(self.home.resolve()), 'mode': 'plus-pro',
            'config': str(config.resolve()), 'agent': str(agent.resolve()), 'suffix': suffix,
            'agent_existed': True, 'config_existed': True, 'files': {str(p.resolve()): {'original': None, 'installed': install.digest(p.read_bytes())}
                     for p in managed},
            'config_entries': {
                'model': {'new': 'model = "gpt-6.2-astra"\n', 'old': 'model = "user"\n'},
                'model_reasoning_effort': {'new': 'model_reasoning_effort = "low"\n', 'old': None}},
        }
        (self.home / install.LEGACY_STATE_FILE).write_text(json.dumps(state))
        self.assertFalse(self.status()['native_policy_ready_at_scope'])
        self.assertEqual(self.run_cli('install'), 0)
        self.assertEqual(self.status()['mode'], 'plus')
        self.assertTrue(self.status()['qa_profile_ready'])
        self.assertIn('## Plus plan', agent.read_text())
        self.assertTrue(all(not p.exists() for p in managed))
        self.assertFalse((self.home / install.LEGACY_STATE_FILE).exists())
        self.assertTrue((self.home / install.STATE_FILE).is_file())
        self.assertTrue((self.home / 'skills/xenon-taskflow/SKILL.md').is_file())
        self.assertTrue((self.home / 'agents/taskflow-qa.toml').is_file())
        self.assertNotIn(install.LEGACY_BEGIN, agent.read_text())
        self.assertEqual(self.run_cli('uninstall'), 0)
        self.assertEqual(evidence.read_bytes(), b'[]')
        self.assertEqual(agent.read_text(), 'my rule\n')
        self.assertEqual(config.read_text(), 'model = "user"\nmodel_reasoning_effort = "medium"\n')

    def test_sol_core_persists_on_paid_upgrade_and_is_reversible(self):
        config = self.home / 'config.toml'
        original = b'model = "my-model"\nmodel_reasoning_effort = "medium"\n[agents]\nenabled = false\n'
        config.write_bytes(original)
        self.assertEqual(self.run_cli('install', 'global', '--mode', 'free', '--sol-core'), 1)
        self.assertEqual(config.read_bytes(), original)
        self.assertEqual(self.run_cli('install', 'global', '--mode', 'plus', '--sol-core'), 0)
        self.assertEqual(self.run_cli('install'), 0)
        settings = tomllib.loads(config.read_text())
        self.assertEqual((settings['model'], settings['model_reasoning_effort']), ('gpt-6.2-sol', 'high'))
        self.assertIs(settings['agents']['enabled'], False)
        self.assertTrue(self.status()['sol_core_configured_at_scope'])
        self.assertEqual(self.run_cli('install', 'global', '--keep-model'), 0)
        self.assertTrue(self.status()['sol_core_configured_at_scope'])
        self.assertEqual(self.run_cli('install', 'global', '--mode', 'free'), 0)
        self.assertEqual(config.read_bytes(), original)
        self.assertFalse(self.status()['sol_core_configured_at_scope'])
        self.assertEqual(self.run_cli('install', 'global', '--mode', 'pro', '--sol-core'), 0)
        config.write_text(config.read_text().replace('"high"', '"xhigh"'))
        self.assertFalse(self.status()['sol_core_configured_at_scope'])
        self.assertEqual(self.run_cli('install', 'global', '--reset-model'), 0)
        self.assertEqual(self.run_cli('uninstall'), 0)
        self.assertEqual(tomllib.loads(config.read_text())['model'], 'my-model')
        self.assertEqual(tomllib.loads(config.read_text())['model_reasoning_effort'], 'xhigh')

    def test_status_detects_skill_and_profile_drift_and_refuses_upgrade(self):
        self.assertEqual(self.run_cli('install', 'global', '--mode', 'pro'), 0)
        skill = self.home / 'skills/xenon-taskflow/SKILL.md'
        qa = self.home / 'agents/taskflow-qa.toml'
        skill.unlink()
        qa.write_text('local edits')
        status = self.status()
        self.assertEqual(status['managed_file_drift'], sorted(str(p.resolve()) for p in (skill, qa)))
        self.assertFalse(status['native_skill_intact'])
        self.assertFalse(status['qa_profile_ready'])
        self.assertEqual(self.run_cli('install'), 1)
        self.assertEqual(self.run_cli('uninstall'), 1)
        self.assertEqual(qa.read_text(), 'local edits')

    def test_partial_paid_install_rolls_back_preexisting_files_and_model(self):
        agent = self.home / 'AGENTS.md'
        config = self.home / 'config.toml'
        agent.write_text('keep my instructions\n')
        config.write_text('model = "my-model"\n')
        prior = {f: f.read_bytes() for f in (agent, config)}
        write = install.write

        def fail_config(path, data, mode=None):
            if path == config.resolve():
                raise OSError('simulated config write failure')
            write(path, data, mode)

        with mock.patch.object(install, 'write', side_effect=fail_config):
            self.assertEqual(self.run_cli('install', 'global', '--mode', 'plus', '--root-model', 'chosen'), 1)
        self.assertEqual({f: f.read_bytes() for f in prior}, prior)
        self.assertFalse(self.status()['installed'])
        self.assertFalse(any(p.is_file() for p in (self.home / 'skills').rglob('*')))
        self.assertFalse(any(p.is_file() for p in (self.home / 'agents').rglob('*')))

    def test_status_identifies_policy_shadowed_by_later_override(self):
        self.assertEqual(self.run_cli('install', 'global', '--mode', 'free'), 0)
        for blocked in (False, True):
            if blocked:
                (self.home / 'AGENTS.override.md').write_text('Different instructions\n')
            with contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(self.run_cli('status'), 0)
            self.assertEqual(json.loads(out.getvalue())['policy_active_at_scope'], not blocked)
        self.assertEqual(self.run_cli('install', 'global', '--mode', 'plus-pro'), 0)
        self.assertFalse((self.home / 'AGENTS.md').exists())
        self.assertIn('Xenon Taskflow', (self.home / 'AGENTS.override.md').read_text())
        self.assertEqual(self.run_cli('uninstall'), 0)
        self.assertEqual((self.home / 'AGENTS.override.md').read_text(), 'Different instructions\n')

    def test_switch_modes_and_restore_agent_limits_and_user_roles(self):
        config = self.home / 'config.toml'
        baseline = 'model = "original"\n[agents]\nmax_threads = 1 # old client\nmax_concurrent_threads_per_session = 1\nenabled = false\n'
        config.write_text(baseline)
        roles = self.home / 'agents'
        roles.mkdir()
        (roles / 'team.toml').write_text('name = "team"\n')
        self.assertEqual(self.run_cli('install', 'global', '--mode', 'plus-pro', '--use-host-agent-limit'), 0)
        self.assertEqual(tomllib.loads(config.read_text())['agents'], {'enabled': False})
        self.assertTrue((roles / 'taskflow-qa.toml').is_file())
        self.assertEqual(self.run_cli('install'), 0)
        self.assertEqual(tomllib.loads(config.read_text())['agents'], {'enabled': False})
        self.assertEqual(self.run_cli('install', 'global', '--mode', 'free'), 0)
        self.assertEqual(tomllib.loads(config.read_text())['model'], 'original')
        self.assertEqual(tomllib.loads(config.read_text())['agents']['max_threads'], 1)
        self.assertFalse((roles / 'taskflow-qa.toml').exists())
        self.assertEqual(self.run_cli('install', 'global', '--mode', 'plus-pro', '--use-host-agent-limit'), 0)
        self.assertEqual(tomllib.loads(config.read_text())['model'], 'original')
        self.assertEqual(self.run_cli('uninstall'), 0)
        self.assertEqual(config.read_text(), baseline)
        self.assertEqual(list(roles.iterdir()), [roles / 'team.toml'])

    def test_keep_model_keeps_current_choice_and_persists_on_update(self):
        self.assertEqual(self.run_cli('install', 'global', '--mode', 'plus-pro'), 0)
        config = self.home / 'config.toml'
        config.write_text('model = "available-on-this-client"\n')
        self.assertEqual(self.run_cli('install', 'global', '--mode', 'free', '--keep-model'), 0)
        self.assertEqual(self.run_cli('install'), 0)
        self.assertEqual(self.run_cli('uninstall'), 0)
        self.assertEqual(config.read_text(), 'model = "available-on-this-client"\n')

    def test_keep_model_preserves_uninstall_backup_for_unchanged_keys(self):
        config = self.home / 'config.toml'
        original = 'model = "original"\nmodel_reasoning_effort = "medium"\n'
        config.write_text(original)
        self.assertEqual(self.run_cli('install', 'global', '--mode', 'plus', '--root-model', 'gpt-6.2-sol'), 0)
        self.assertEqual(self.run_cli('install', 'global', '--keep-model'), 0)
        self.assertEqual(self.run_cli('install'), 0)
        self.assertEqual(tomllib.loads(config.read_text())['model'], 'gpt-6.2-sol')
        self.assertEqual(self.run_cli('uninstall'), 0)
        self.assertEqual(config.read_text(), original)

    def test_keep_model_never_adopts_model_text_inside_a_string(self):
        config = self.home / 'config.toml'
        config.write_text('model = "original"\n')
        self.assertEqual(self.run_cli('install', 'global', '--mode', 'plus', '--root-model', 'gpt-6.2-sol'), 0)
        edited = 'developer_instructions = """\nmodel = "gpt-6.2-sol"\n"""\n'
        config.write_text(edited)
        self.assertEqual(self.run_cli('install', 'global', '--keep-model'), 0)
        self.assertEqual(self.run_cli('install'), 0)
        self.assertEqual(self.run_cli('uninstall'), 0)
        self.assertEqual(config.read_text(), edited)

    def test_paid_sol_override_persists_until_mode_switch(self):
        self.assertEqual(self.run_cli('install', 'global', '--mode', 'plus', '--root-model', 'gpt-6.2-sol'), 0)
        self.assertEqual(self.run_cli('install'), 0)
        config = self.home / 'config.toml'
        self.assertEqual(tomllib.loads(config.read_text())['model'], 'gpt-6.2-sol')
        self.assertEqual(self.run_cli('install', 'global', '--reset-model'), 0)
        self.assertFalse(config.exists())
        self.assertEqual(self.run_cli('install', 'global', '--mode', 'free'), 0)
        self.assertEqual(self.run_cli('install', 'global', '--mode', 'plus-pro'), 0)
        self.assertFalse(config.exists())

    def test_complex_or_drifted_limits_are_not_overwritten(self):
        config = self.home / 'config.toml'
        original = 'agents = { max_threads = 1, enabled = true }\n'
        config.write_text(original)
        self.assertEqual(self.run_cli('install', 'global', '--mode', 'plus', '--use-host-agent-limit'), 1)
        self.assertEqual(config.read_text(), original)
        self.assertFalse((self.home / 'AGENTS.md').exists())
        config.write_text('[agents]\nmax_threads = 1\n')
        self.assertEqual(self.run_cli('install', 'global', '--mode', 'plus', '--use-host-agent-limit'), 0)
        with config.open('a') as stream:
            stream.write('max_threads = 2\n')
        self.assertEqual(self.run_cli('uninstall'), 1)
        self.assertEqual(tomllib.loads(config.read_text())['agents']['max_threads'], 2)

    def test_explicit_model_reset_preserves_later_settings_on_uninstall(self):
        config = self.home / 'config.toml'
        original = 'model = "original"\nmodel_reasoning_effort = "medium"\n'
        config.write_text(original)
        self.assertEqual(self.run_cli('install', 'global', '--mode', 'pro', '--root-model', 'chosen'), 0)
        edited = 'model_reasoning_effort = "high"\n[agents]\nmax_threads = 7\n'
        config.write_text(edited)
        self.assertEqual(self.run_cli('install'), 1)
        self.assertEqual(config.read_text(), edited)
        self.assertEqual(self.run_cli('install', 'global', '--reset-model'), 0)
        self.assertEqual(config.read_text(), edited)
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

    def status(self, scope='global'):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(self.run_cli('status', scope), 0)
        return json.loads(out.getvalue())

    def test_global_round_trip_and_idempotence(self):
        (self.home / 'AGENTS.md').write_text('user rules\n')
        original_config = 'sandbox_mode = "workspace-write"\nmodel = "old"\n[agents]\nmax_threads = 12\n'
        (self.home / 'config.toml').write_text(original_config)
        self.assertEqual(self.run_cli('install'), 0)
        first = (self.home / 'AGENTS.md').read_bytes()
        self.assertEqual(self.run_cli('install'), 0)
        self.assertEqual((self.home / 'AGENTS.md').read_bytes(), first)
        self.assertIn('max_threads = 12', (self.home / 'config.toml').read_text())
        self.assertEqual((self.home / 'config.toml').read_text(), original_config)
        with (self.home / 'AGENTS.md').open('a') as f:
            f.write('later rule\n')
        self.assertEqual(self.run_cli('uninstall'), 0)
        self.assertIn('later rule', (self.home / 'AGENTS.md').read_text())
        self.assertNotIn(install.BEGIN, (self.home / 'AGENTS.md').read_text())
        self.assertEqual((self.home / 'config.toml').read_text(), original_config)
        self.assertFalse((self.home / 'skills/xenon-taskflow/SKILL.md').exists())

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
        state = self.home / '.xenon-taskflow-install.json'
        lock = self.home / '.xenon-taskflow-install.json.lock'
        self.assertEqual(stat.S_IMODE(state.stat().st_mode), 0o600)
        self.assertEqual(stat.S_IMODE(lock.stat().st_mode), 0o600)
        os.chmod(agent, 0o640)
        os.chmod(config, 0o640)
        self.assertEqual(self.run_cli('uninstall'), 0)
        self.assertEqual(stat.S_IMODE(agent.stat().st_mode), 0o640)
        self.assertEqual(stat.S_IMODE(config.stat().st_mode), 0o640)

    def test_manifest_traversal_refused(self):
        self.assertEqual(self.run_cli('install'), 0)
        state_path = self.home / '.xenon-taskflow-install.json'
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
        self.assertTrue((self.workspace / '.agents/skills/xenon-taskflow/SKILL.md').exists())
        self.assertEqual(self.run_cli('uninstall', 'workspace'), 0)
        self.assertEqual((self.workspace / 'AGENTS.override.md').read_text().strip(), 'override')

    def test_collision_refuses_without_partial_install(self):
        path = self.home / 'agents/taskflow-builder.toml'
        path.parent.mkdir()
        path.write_text('private')
        self.assertEqual(self.run_cli('install', 'global', '--mode', 'plus'), 1)
        self.assertFalse((self.home / '.xenon-taskflow-install.json').exists())
        self.assertFalse((self.home / 'AGENTS.md').exists())
        self.assertEqual(path.read_text(), 'private')

    def test_drift_refuses_uninstall(self):
        self.assertEqual(self.run_cli('install'), 0)
        path = self.home / 'skills/xenon-taskflow/SKILL.md'
        path.write_text('changed')
        self.assertEqual(self.run_cli('uninstall'), 1)
        self.assertTrue((self.home / '.xenon-taskflow-install.json').exists())


if __name__ == '__main__':
    unittest.main()
