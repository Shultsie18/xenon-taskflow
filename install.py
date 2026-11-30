#!/usr/bin/env python3
"""Reversible, conservative installer for Xenon Taskflow in Codex."""
from __future__ import annotations

import argparse
from contextlib import contextmanager
import fcntl
import stat
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import tomllib

ROOT = Path(__file__).resolve().parent
BEGIN = '<!-- xenon-taskflow-install:start -->'
END = '<!-- xenon-taskflow-install:end -->'
LEGACY_BEGIN = '<!-- ultra-optimized-install:start -->'
LEGACY_END = '<!-- ultra-optimized-install:end -->'
NEXUS_BEGIN = '<!-- xenon-nexus-install:start -->'
NEXUS_END = '<!-- xenon-nexus-install:end -->'
STATE_FILE = '.xenon-taskflow-install.json'
LEGACY_STATE_FILE = '.ultra-optimized-install.json'
SKILL_NAME = 'xenon-taskflow'
LEGACY_SKILLS = ('ultra-optimized', 'xenon-nexus')
MODES = ('free', 'plus', 'pro', 'plus-pro')
SOL_CORE = 'gpt-6.2-sol'
SKILL_SOURCE = Path('.agents/skills') / SKILL_NAME
SELECTOR = Path('scripts/selector.py')
ROUTER_FILES = (SELECTOR, Path('scripts/routes.json'), Path('scripts/evidence/trials.json'),
                Path('scripts/evidence/rates.json'))
SKILL_FILES = (Path('SKILL.md'), Path('scripts/review.py'))
ROLES = ('builder', 'qa', 'reviewer', 'scout', 'solver')
PROFILES = tuple(f'taskflow-{role}' for role in ROLES)
AGENT_LIMITS = ('max_concurrent_threads_per_session', 'max_threads')
READS: dict[Path, tuple[bytes | None, int | None]] | None = None


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def encoded(data: bytes | None) -> str | None:
    return None if data is None else base64.b64encode(data).decode('ascii')


def decoded(value: str | None) -> bytes | None:
    return None if value is None else base64.b64decode(value)


def refuse_symlinks(path: Path) -> None:
    for part in (path, *path.parents):
        if part.is_symlink():
            raise ValueError(f'symlink refused: {part}')


def read(path: Path) -> bytes | None:
    refuse_symlinks(path)
    data = path.read_bytes() if path.exists() else None
    if READS is not None:
        READS.setdefault(path, (data, stat.S_IMODE(path.stat().st_mode) if data is not None else None))
    return data


def write(path: Path, data: bytes | None, mode: int | None = None) -> None:
    refuse_symlinks(path)
    if data is None:
        path.unlink(missing_ok=True)
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        f.write(data)
        name = f.name
    default_mode = 0o600 if path.name in (STATE_FILE, LEGACY_STATE_FILE) else 0o644
    os.chmod(name, mode if mode is not None else (stat.S_IMODE(path.stat().st_mode) if path.exists() else default_mode))
    os.replace(name, path)


def agent_add(old: bytes | None, payload: bytes) -> tuple[bytes, str]:
    text = (old or b'').decode('utf-8')
    if any(marker in text for marker in (BEGIN, END, NEXUS_BEGIN, NEXUS_END, LEGACY_BEGIN, LEGACY_END)):
        raise ValueError('untracked AGENTS marker collision')
    separator = '\n' if text and text.endswith('\n') else ('\n\n' if text else '')
    body = payload.decode('utf-8')
    suffix = separator + BEGIN + '\n' + body + ('' if body.endswith('\n') else '\n') + END + '\n'
    return (text + suffix).encode(), suffix


def agent_remove(current: bytes, suffix: str) -> bytes | None:
    text = current.decode('utf-8')
    if text.count(suffix) != 1:
        raise ValueError('AGENTS managed block drift')
    text = text.replace(suffix, '', 1)
    return text.encode() if text else None


def config_edit(old: bytes | None, settings: dict[str, str]) -> tuple[bytes | None, dict]:
    if not settings:
        return old, {}
    text = (old or b'').decode('utf-8')
    if text and not text.endswith('\n'):
        raise ValueError('config without final newline refused')
    original_values = tomllib.loads(text)
    lines = text.splitlines(keepends=True)
    root_end = next((i for i, line in enumerate(lines) if re.match(r'^\s*\[', line)), len(lines))
    entries = {}
    for key, value in settings.items():
        matches = [i for i, line in enumerate(lines[:root_end]) if re.match(r'^\s*' + key + r'\s*=', line)]
        if len(matches) > 1:
            raise ValueError(f'duplicate root TOML key: {key}')
        if matches:
            i = matches[0]
            if not re.fullmatch(r'\s*' + key + r'\s*=\s*"[^"\n]*"\s*(?:#.*)?\n?', lines[i]):
                raise ValueError(f'complex root TOML key refused: {key}')
            entries[key] = {'old': lines[i], 'new': f'{key} = "{value}"\n'}
            lines[i] = entries[key]['new']
        else:
            entries[key] = {'old': None, 'new': f'{key} = "{value}"\n'}
            lines.insert(root_end, entries[key]['new'])
            root_end += 1
    result = ''.join(lines)
    parsed = tomllib.loads(result)
    if parsed != original_values | settings:
        raise ValueError('unrelated TOML values changed')
    return result.encode(), entries


def config_remove(current: bytes | None, entries: dict, retain_edited_keys: bool = False) -> bytes | None:
    if not entries:
        return current
    text = (current or b'').decode('utf-8')
    expected = tomllib.loads(text)
    lines = text.splitlines(keepends=True)
    root_end = next((i for i, line in enumerate(lines) if re.match(r'^\s*\[', line)), len(lines))
    for key, item in entries.items():
        matches = [i for i, line in enumerate(lines[:root_end]) if re.match(r'^\s*' + key + r'\s*=', line)]
        managed = tomllib.loads(item['new'])
        if len(matches) != 1 or lines[matches[0]] != item['new'] or expected.get(key) != managed[key]:
            if retain_edited_keys:
                continue
            raise ValueError(f'config managed key drift: {key}')
        i = matches[0]
        if item['old'] is None:
            del lines[i]
            root_end -= 1
            del expected[key]
        else:
            lines[i] = item['old']
            expected[key] = tomllib.loads(item['old'])[key]
    result = ''.join(lines)
    if tomllib.loads(result) != expected:
        raise ValueError('restoring model settings would change unrelated TOML values')
    return result.encode()


def unchanged_model_entries(current: bytes | None, entries: dict) -> dict:
    text = (current or b'').decode('utf-8')
    parsed = tomllib.loads(text)
    lines = text.splitlines(keepends=True)
    root_end = next((i for i, line in enumerate(lines) if re.match(r'^\s*\[', line)), len(lines))
    return {key: entry for key, entry in entries.items()
            if entry['new'] in lines[:root_end] and parsed.get(key) == tomllib.loads(entry['new'])[key]}


def agent_limit_marker(key: str) -> str:
    return f'# ultra-optimized: defer agents.{key} to host\n'


def edit_agent_limits(config: bytes | None) -> tuple[bytes | None, dict[str, str]]:
    text = (config or b'').decode('utf-8')
    expected = tomllib.loads(text)
    agents = expected.get('agents', {})
    limits = set(AGENT_LIMITS) & agents.keys() if isinstance(agents, dict) else set()
    if not limits:
        return config, {}
    lines = text.splitlines(keepends=True)
    section = None
    old = {}
    for index, line in enumerate(lines):
        header = re.match(r'^\s*\[([^\]]+)\]\s*(?:#.*)?$', line.rstrip('\r\n'))
        if line.lstrip().startswith('['):
            section = header[1].strip() if header else None
        if section != 'agents':
            continue
        match = re.match(r'^\s*(\w+)\s*=\s*\d[\d_]*\s*(?:#.*)?$', line.rstrip('\r\n'))
        if match and match[1] in limits:
            key = match[1]
            marker = agent_limit_marker(key)
            if marker in lines:
                raise ValueError(f'untracked agent limit marker: {key}')
            old[key] = line
            lines[index] = marker
    if old.keys() != limits:
        raise ValueError('agent limits must be plain integer assignments inside [agents]')
    for key in limits:
        del agents[key]
    result = ''.join(lines)
    if tomllib.loads(result) != expected:
        raise ValueError('clearing agent limits would change unrelated TOML values')
    return result.encode(), old


def restore_agent_limits(config: bytes | None, entries: dict[str, str]) -> bytes | None:
    if not entries:
        return config
    text = (config or b'').decode('utf-8')
    expected = tomllib.loads(text)
    agents = expected.get('agents')
    if not isinstance(agents, dict):
        raise ValueError('managed [agents] table drift')
    lines = text.splitlines(keepends=True)
    for key, old in entries.items():
        if key not in AGENT_LIMITS or key in agents or lines.count(agent_limit_marker(key)) != 1:
            raise ValueError(f'managed agent limit drift: {key}')
        value = tomllib.loads(old)
        if value.keys() != {key} or type(value[key]) is not int:
            raise ValueError(f'invalid saved agent limit: {key}')
        agents[key] = value[key]
        lines[lines.index(agent_limit_marker(key))] = old
    result = ''.join(lines)
    if tomllib.loads(result) != expected:
        raise ValueError('restoring agent limits would change unrelated TOML values')
    return result.encode()


def targets(scope: str, home: Path, workspace: Path) -> tuple[Path, Path, Path, Path]:
    if scope == 'global':
        return home, home / STATE_FILE, home / 'config.toml', home / 'skills' / SKILL_NAME
    return workspace, workspace / '.codex' / STATE_FILE, workspace / '.codex/config.toml', workspace / '.agents/skills' / SKILL_NAME


def read_state(state_path: Path) -> tuple[Path, dict]:
    legacy_path = state_path.with_name(LEGACY_STATE_FILE)
    current, legacy = read(state_path), read(legacy_path)
    if current is not None and legacy is not None:
        raise ValueError('two installation manifests found in the same scope')
    if current is not None:
        return state_path, json.loads(current)
    if legacy is not None:
        return legacy_path, json.loads(legacy)
    return state_path, {}


@contextmanager
def lock_legacy_install(state_path: Path):
    legacy = state_path.with_name(LEGACY_STATE_FILE)
    if read(legacy) is None:
        yield
    else:
        with target_lock(legacy.with_name(legacy.name + '.lock')):
            yield


def policy_active(base: Path, state: dict) -> bool:
    """Check the managed block at this scope with Codex's file precedence."""
    for name in ('AGENTS.override.md', 'AGENTS.md'):
        path = base / name
        data = read(path)
        if data and data.strip():
            return str(path) == state['agent'] and data.count(state['suffix'].encode()) == 1
    return False


def source_files(scope: str, skill_dir: Path, base: Path, mode: str) -> dict[Path, bytes]:
    dest = {skill_dir / name: (ROOT / SKILL_SOURCE / name).read_bytes() for name in SKILL_FILES}
    if mode == 'free':
        return dest
    agents = base / ('agents' if scope == 'global' else '.codex/agents')
    for role in PROFILES:
        profile = f'{role}.toml'
        dest[agents / profile] = (ROOT / '.codex/agents' / profile).read_bytes()
    return dest


def validate_state(state: dict, scope: str, base: Path, config_path: Path, skill_dir: Path) -> None:
    if state.get('schema', 1) not in (1, 2):
        raise ValueError('unsupported installation state version')
    if state.get('scope') != scope or state.get('base') != str(base):
        raise ValueError('installation state belongs to a different target')
    if state.get('config') != str(config_path):
        raise ValueError('invalid state config path')
    agent_options = {str(base / 'AGENTS.md'), str(base / 'AGENTS.override.md')}
    if state.get('agent') not in agent_options:
        raise ValueError('invalid state AGENTS path')
    agent_dir = base / ('agents' if scope == 'global' else '.codex/agents')
    skill_roots = (skill_dir, *(skill_dir.with_name(name) for name in LEGACY_SKILLS))
    for name in state.get('files', {}):
        if not isinstance(name, str) or not os.path.isabs(name) or os.path.normpath(name) != name or '..' in Path(name).parts:
            raise ValueError('noncanonical state managed path')
        path = Path(name)
        skill_owned = any(path.is_relative_to(root) and path != root for root in skill_roots)
        profile_owned = path.parent == agent_dir and re.fullmatch(r'(?:ultra|nexus|taskflow)-[A-Za-z0-9_-]+\.toml', path.name)
        if not (skill_owned or profile_owned):
            raise ValueError('invalid state managed file path')


def plan_install(scope: str, home: Path, workspace: Path, keep_model: bool, reset_model: bool = False,
                 mode: str | None = None, host_agent_limit: bool | None = None,
                 root_model: str | None = None, sol_core: bool = False) -> tuple[dict, dict[Path, bytes | None], Path]:
    base, state_path, config_path, skill_dir = targets(scope, home, workspace)
    prior_state_path, old_state = read_state(state_path)
    if old_state:
        validate_state(old_state, scope, base, config_path, skill_dir)
    previous_mode = old_state.get('mode', 'plus-pro') if old_state else 'free'
    previous_mode = 'plus' if previous_mode == 'plus-pro' else previous_mode
    mode = mode or previous_mode
    mode = 'plus' if mode == 'plus-pro' else mode
    if mode not in ('free', 'plus', 'pro'):
        raise ValueError(f'unknown installation plan: {mode}')
    if sol_core:
        root_model = SOL_CORE
    if root_model and (mode == 'free' or not re.fullmatch(r'[A-Za-z0-9._-]+', root_model)):
        raise ValueError('--root-model requires a paid plan and a valid model ID from your client')
    if host_agent_limit is None:
        host_agent_limit = old_state.get('host_agent_limit', False) if mode == previous_mode else False
    if host_agent_limit and mode == 'free':
        raise ValueError('--use-host-agent-limit requires a paid plan')
    if root_model is None and not (keep_model or reset_model) and mode == previous_mode:
        root_model = old_state.get('root_model')
        sol_core = old_state.get('sol_core', False)
        keep_model = old_state.get('keep_model', False)
    agent_path = base / ('AGENTS.override.md' if (base / 'AGENTS.override.md').exists() else 'AGENTS.md')
    changes: dict[Path, bytes | None] = {}
    files = {}
    checkout_files = {}
    sources = source_files(scope, skill_dir, base, mode)
    for path, data in sources.items():
        current = read(path)
        if scope == 'workspace' and base == ROOT:
            checkout_files[str(path)] = digest(data)
            continue
        prior = (old_state or {}).get('files', {}).get(str(path))
        if prior:
            if current is None or digest(current) != prior['installed']:
                raise ValueError(f'managed file drift: {path}')
            original = prior['original']
        elif current is not None:
            if current != data:
                raise ValueError(f'file collision: {path}')
            original = encoded(current)
        else:
            original = None
        files[str(path)] = {'original': original, 'original_mode': prior.get('original_mode') if prior else (stat.S_IMODE(path.stat().st_mode) if current is not None else None), 'installed': digest(data)}
        changes[path] = data
    current_names = set(map(str, sources))
    retired_modes = {}
    for name, item in (old_state or {}).get('files', {}).items():
        if name not in current_names:
            path = Path(name)
            current = read(path)
            if current is None or digest(current) != item['installed']:
                raise ValueError(f'managed file drift: {path}')
            changes[path] = decoded(item['original'])
            retired_modes[name] = item.get('original_mode')
    agent_existed = read(agent_path) is not None
    if old_state:
        previous_agent = Path(old_state['agent'])
        old_agent = agent_remove(read(previous_agent) or b'', old_state['suffix'])
        if previous_agent != agent_path:
            changes[previous_agent] = old_agent if old_agent is not None or not old_state.get('agent_existed') else b''
            old_agent = read(agent_path)
        else:
            agent_existed = old_state.get('agent_existed', agent_existed)
    else:
        old_agent = read(agent_path)
    payload = ROOT / 'payload'
    policy_paths = (payload / 'AGENTS.md', payload / f'AGENTS.{mode}.md')
    block = '\n'.join(path.read_text(encoding='utf-8') for path in policy_paths)
    if agent_path.resolve() in policy_paths:
        raise ValueError('AGENTS source collision')
    changes[agent_path], suffix = agent_add(old_agent, block.encode())
    original_config = read(config_path)
    current_config = restore_agent_limits(original_config, old_state.get('agent_limit_entries', {}))
    previous_entries = old_state.get('config_entries', {})
    if keep_model:
        new_config, entries = current_config, unchanged_model_entries(current_config, previous_entries)
        sol_core = mode != 'free' and bool(old_state.get('sol_core')) and entries.keys() >= {'model', 'model_reasoning_effort'}
    else:
        # Return legacy fixed defaults to the user's prior configuration. Preserve
        # later picker edits when releasing the workflow's ownership of a key.
        current_config = config_remove(current_config, previous_entries,
                                       retain_edited_keys=reset_model or root_model is None)
        settings = {'model': root_model} if root_model else {}
        if sol_core:
            settings['model_reasoning_effort'] = 'high'
        new_config, entries = config_edit(current_config, settings)
    limit_entries = {}
    if host_agent_limit:
        new_config, limit_entries = edit_agent_limits(new_config)
    if new_config != original_config:
        if new_config == b'' and not old_state.get('config_existed', original_config is not None):
            new_config = None
        changes[config_path] = new_config
    state = {
        'agent_existed': agent_existed,
        'schema': 2,
        'config_existed': old_state.get('config_existed', original_config is not None),
        'version': (ROOT / 'VERSION').read_text().strip(),
        'scope': scope, 'base': str(base), 'mode': mode,
        'root_model': None if keep_model else root_model,
        'keep_model': keep_model,
        'sol_core': sol_core,
        'host_agent_limit': host_agent_limit, 'agent_limit_entries': limit_entries,
        'agent': str(agent_path), 'suffix': suffix, 'config': str(config_path),
        'config_entries': entries, 'files': files, 'retired_modes': retired_modes,
        'checkout_files': checkout_files,
    }
    changes[state_path] = (json.dumps(state, indent=2, sort_keys=True) + '\n').encode()
    if prior_state_path != state_path:
        changes[prior_state_path] = None
    return state, changes, state_path


def installation_status(scope: str, home: Path, workspace: Path) -> dict:
    base, state_path, config_path, skill_dir = targets(scope, home, workspace)
    _, state = read_state(state_path)
    if state:
        validate_state(state, scope, base, config_path, skill_dir)
    expected = {name: item['installed'] for name, item in state.get('files', {}).items()}
    # Checkout-owned sources are observed for self-installs but never removed.
    if scope == 'workspace' and state.get('checkout_files'):
        known = {skill_dir / filename for filename in (*SKILL_FILES, *ROUTER_FILES, Path('references/evaluation.md'))}
        known.update(base / '.codex/agents' / f'{role}.toml' for role in PROFILES)
        for path in known:
            if str(path) in state['checkout_files']:
                expected[str(path)] = state['checkout_files'][str(path)]
    drift = []
    for name, installed in expected.items():
        data = read(Path(name))
        if data is None or digest(data) != installed:
            drift.append(name)
    mode = state.get('mode', 'plus-pro') if state else None
    intact = expected.keys() - set(drift)
    legacy_skill = skill_dir.with_name(LEGACY_SKILLS[0])
    selector = legacy_skill / SELECTOR
    roles_dir = config_path.parent / 'agents'
    qa = {str(roles_dir / f'{name}-qa.toml') for name in ('ultra', 'nexus', 'taskflow')}
    policy_visible = policy_active(base, state) if state else False
    sol_core_configured = False
    if state.get('sol_core'):
        managed = unchanged_model_entries(read(config_path), state.get('config_entries', {}))
        sol_core_configured = {'model', 'model_reasoning_effort'} <= managed.keys()
    return {
        'installed': bool(state), 'version': state.get('version'), 'mode': mode, 'scope': scope,
        'policy_active_at_scope': policy_visible,
        'native_policy_ready_at_scope': bool(state.get('schema') == 2 and policy_visible),
        'native_skill_intact': bool(state.get('schema') == 2 and any(str(path / 'SKILL.md') in intact for path in (skill_dir, *(skill_dir.with_name(name) for name in LEGACY_SKILLS)))),
        'review_tool_ready': str(skill_dir / 'scripts/review.py') in intact,
        'adaptive_router_ready': mode == 'plus-pro' and
            {str(legacy_skill / path) for path in ROUTER_FILES} <= intact,
        'selector_path': str(selector) if mode == 'plus-pro' and str(selector) in expected else None,
        'sol_core_configured_at_scope': sol_core_configured,
        'qa_profile_ready': mode in ('plus', 'pro', 'plus-pro') and bool(qa & intact),
        'managed_file_drift': sorted(drift), 'base': str(base),
    }


def plan_uninstall(scope: str, home: Path, workspace: Path) -> tuple[dict, dict[Path, bytes | None], Path]:
    base, state_path, config_path, skill_dir = targets(scope, home, workspace)
    state_path, state = read_state(state_path)
    if not state:
        raise ValueError('no installation state')
    validate_state(state, scope, base, config_path, skill_dir)
    changes = {}
    for name, item in state['files'].items():
        path = Path(name)
        current = read(path)
        if current is None or digest(current) != item['installed']:
            raise ValueError(f'managed file drift: {path}')
        changes[path] = decoded(item['original'])
    agent = Path(state['agent'])
    changes[agent] = agent_remove(read(agent) or b'', state['suffix'])
    if changes[agent] is None and state.get('agent_existed'):
        changes[agent] = b''
    config = Path(state['config'])
    if state['config_entries'] or state.get('agent_limit_entries'):
        restored = restore_agent_limits(read(config), state.get('agent_limit_entries', {}))
        changes[config] = config_remove(restored, state['config_entries'])
        if changes[config] == b'' and not state.get('config_existed'):
            changes[config] = None
    changes[state_path] = None
    return state, changes, state_path


def apply(changes: dict[Path, bytes | None], state: dict, uninstall: bool) -> None:
    expected = READS or {}
    for path in changes:
        data = read(path)
        if path not in expected or data != expected[path][0] or (data is not None and stat.S_IMODE(path.stat().st_mode) != expected[path][1]):
            raise ValueError(f'intervening change refused: {path}')
    done = []
    try:
        for path, data in changes.items():
            old, mode = expected[path]
            target_mode = 0o600 if path.name in (STATE_FILE, LEGACY_STATE_FILE) else mode
            if not uninstall and str(path) in state.get('retired_modes', {}):
                target_mode = state['retired_modes'][str(path)]
            if uninstall:
                if str(path) in state['files']:
                    target_mode = state['files'][str(path)].get('original_mode')
                elif str(path) == state['agent'] or str(path) == state['config']:
                    target_mode = mode
            if data != old or (data is not None and target_mode != mode):
                write(path, data, target_mode)
                done.append(path)
    except Exception as cause:
        failures = []
        for path in reversed(done):
            try:
                write(path, expected[path][0], expected[path][1])
            except Exception as exc:
                failures.append(f'{path}: {exc}')
        if failures:
            raise RuntimeError(f'{cause}; rollback failures: {"; ".join(failures)}') from cause
        raise


@contextmanager
def target_lock(path: Path):
    refuse_symlinks(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor = os.open(path, os.O_CREAT | os.O_RDWR, 0o600)
    with os.fdopen(descriptor, 'a+b') as handle:
        os.fchmod(handle.fileno(), 0o600)
        fcntl.flock(handle, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(handle, fcntl.LOCK_UN)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('install', 'status', 'uninstall'))
    parser.add_argument('--scope', choices=('global', 'workspace'), required=True)
    parser.add_argument('--codex-home', type=Path, default=Path(os.environ.get('CODEX_HOME', '~/.codex')).expanduser())
    parser.add_argument('--workspace', type=Path, default=Path.cwd())
    parser.add_argument('--mode', choices=MODES, help='plan for this scope (fresh default: free; legacy plus-pro maps to plus)')
    parser.add_argument('--use-host-agent-limit', action=argparse.BooleanOptionalAction, default=None,
                        help='on Plus/Pro, remove local agent-cap overrides and use Codex host defaults')
    model = parser.add_mutually_exclusive_group()
    model.add_argument('--keep-model', action='store_true')
    model.add_argument('--reset-model', action='store_true', help='release workflow-owned model settings, keeping later user edits')
    model.add_argument('--sol-core', action='store_true', help='paid opt-in: configure GPT-6.2 Sol at high effort after confirming availability')
    model.add_argument('--root-model', help='explicit paid-plan model ID confirmed available in your Codex client')
    args = parser.parse_args(argv)
    if args.command != 'install' and (args.mode or args.use_host_agent_limit is not None or
                                      args.keep_model or args.reset_model or args.root_model or args.sol_core):
        parser.error('mode, model, and agent-limit options require install')
    home, workspace = args.codex_home.expanduser().resolve(), args.workspace.expanduser().resolve()
    try:
        if args.command == 'status':
            print(json.dumps(installation_status(args.scope, home, workspace), indent=2))
        else:
            global READS
            _, state_path, _, _ = targets(args.scope, home, workspace)
            with target_lock(state_path.with_name(state_path.name + '.lock')), lock_legacy_install(state_path):
                READS = {}
                try:
                    if args.command == 'install':
                        state, changes, _ = plan_install(args.scope, home, workspace, args.keep_model,
                            args.reset_model, args.mode, args.use_host_agent_limit, args.root_model, args.sol_core)
                    else:
                        state, changes, _ = plan_uninstall(args.scope, home, workspace)
                    apply(changes, state, args.command == 'uninstall')
                finally:
                    READS = None
            print(f"{args.command} complete: {args.scope} ({state.get('mode', 'plus-pro')})")
        return 0
    except (OSError, ValueError, UnicodeError, KeyError, RuntimeError, json.JSONDecodeError) as exc:
        print(f'error: {exc}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
