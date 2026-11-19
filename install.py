#!/usr/bin/env python3
"""Reversible, conservative installer for the ultra-optimized Codex bundle."""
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
BEGIN = '<!-- ultra-optimized-install:start -->'
END = '<!-- ultra-optimized-install:end -->'
MODEL = 'gpt-6.2-astra'
EFFORT = 'low'
KEYS = {'model': MODEL, 'model_reasoning_effort': EFFORT}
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
    default_mode = 0o600 if path.name == '.ultra-optimized-install.json' else 0o644
    os.chmod(name, mode if mode is not None else (stat.S_IMODE(path.stat().st_mode) if path.exists() else default_mode))
    os.replace(name, path)


def agent_add(old: bytes | None, payload: bytes) -> tuple[bytes, str]:
    text = (old or b'').decode('utf-8')
    if BEGIN in text or END in text:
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


def config_edit(old: bytes | None, keep_model: bool) -> tuple[bytes | None, dict]:
    if keep_model:
        return old, {}
    text = (old or b'').decode('utf-8')
    if text and not text.endswith('\n'):
        raise ValueError('config without final newline refused')
    original_values = tomllib.loads(text)
    lines = text.splitlines(keepends=True)
    root_end = next((i for i, line in enumerate(lines) if re.match(r'^\s*\[', line)), len(lines))
    entries = {}
    for key, value in KEYS.items():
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
    if any(parsed.get(key) != value for key, value in KEYS.items()):
        raise ValueError('generated model settings failed TOML validation')
    if {k: v for k, v in parsed.items() if k not in KEYS} != {k: v for k, v in original_values.items() if k not in KEYS}:
        raise ValueError('unrelated TOML values changed')
    return result.encode(), entries


def config_remove(current: bytes | None, entries: dict, retain_edited_keys: bool = False) -> bytes | None:
    if not entries:
        return current
    lines = (current or b'').decode('utf-8').splitlines(keepends=True)
    root_end = next((i for i, line in enumerate(lines) if re.match(r'^\s*\[', line)), len(lines))
    for key, item in entries.items():
        matches = [i for i, line in enumerate(lines[:root_end]) if re.match(r'^\s*' + key + r'\s*=', line)]
        if len(matches) != 1 or lines[matches[0]] != item['new']:
            if retain_edited_keys:
                continue
            raise ValueError(f'config managed key drift: {key}')
        i = matches[0]
        if item['old'] is None:
            del lines[i]
            root_end -= 1
        else:
            lines[i] = item['old']
    result = ''.join(lines).encode()
    return result


def targets(scope: str, home: Path, workspace: Path) -> tuple[Path, Path, Path, Path]:
    if scope == 'global':
        return home, home / '.ultra-optimized-install.json', home / 'config.toml', home / 'skills/ultra-optimized'
    return workspace, workspace / '.codex/.ultra-optimized-install.json', workspace / '.codex/config.toml', workspace / '.agents/skills/ultra-optimized'


def source_files(scope: str, skill_dir: Path, base: Path) -> dict[Path, bytes]:
    dest = {}
    for src in sorted((ROOT / '.agents/skills/ultra-optimized').rglob('*')):
        if src.is_file():
            dest[skill_dir / src.relative_to(ROOT / '.agents/skills/ultra-optimized')] = src.read_bytes()
    agents = base / ('agents' if scope == 'global' else '.codex/agents')
    for src in sorted((ROOT / '.codex/agents').glob('ultra-*.toml')):
        dest[agents / src.name] = src.read_bytes()
    return dest


def validate_state(state: dict, scope: str, base: Path, config_path: Path, skill_dir: Path) -> None:
    if state.get('scope') != scope or state.get('base') != str(base):
        raise ValueError('installation state belongs to a different target')
    if state.get('config') != str(config_path):
        raise ValueError('invalid state config path')
    agent_options = {str(base / 'AGENTS.md'), str(base / 'AGENTS.override.md')}
    if state.get('agent') not in agent_options:
        raise ValueError('invalid state AGENTS path')
    agent_dir = base / ('agents' if scope == 'global' else '.codex/agents')
    for name in state.get('files', {}):
        if not isinstance(name, str) or not os.path.isabs(name) or os.path.normpath(name) != name or '..' in Path(name).parts:
            raise ValueError('noncanonical state managed path')
        path = Path(name)
        skill_owned = path.is_relative_to(skill_dir) and path != skill_dir
        profile_owned = path.parent == agent_dir and re.fullmatch(r'ultra-[A-Za-z0-9_-]+\.toml', path.name)
        if not (skill_owned or profile_owned):
            raise ValueError('invalid state managed file path')


def plan_install(scope: str, home: Path, workspace: Path, keep_model: bool, reset_model: bool = False) -> tuple[dict, dict[Path, bytes | None], Path]:
    base, state_path, config_path, skill_dir = targets(scope, home, workspace)
    state_bytes = read(state_path)
    old_state = json.loads(state_bytes) if state_bytes else None
    if old_state:
        validate_state(old_state, scope, base, config_path, skill_dir)
    agent_path = base / ('AGENTS.override.md' if (base / 'AGENTS.override.md').exists() else 'AGENTS.md')
    if old_state:
        agent_path = Path(old_state['agent'])
    changes: dict[Path, bytes | None] = {}
    files = {}
    for path, data in source_files(scope, skill_dir, base).items():
        current = read(path)
        if scope == 'workspace' and base.resolve() == ROOT and (path.is_relative_to(ROOT / '.agents/skills/ultra-optimized') or path.is_relative_to(ROOT / '.codex/agents')):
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
    current_names = {str(path) for path in source_files(scope, skill_dir, base)}
    retired_modes = {}
    for name, item in (old_state or {}).get('files', {}).items():
        if name not in current_names:
            path = Path(name)
            current = read(path)
            if current is None or digest(current) != item['installed']:
                raise ValueError(f'managed file drift: {path}')
            changes[path] = decoded(item['original'])
            retired_modes[name] = item.get('original_mode')
    old_agent = read(agent_path)
    if old_state:
        old_agent = agent_remove(old_agent or b'', old_state['suffix'])
    block = (ROOT / 'payload/AGENTS.md').read_text()
    if agent_path.resolve() == (ROOT / 'payload/AGENTS.md').resolve():
        raise ValueError('AGENTS source collision')
    changes[agent_path], suffix = agent_add(old_agent, block.encode())
    current_config = read(config_path)
    if old_state:
        current_config = config_remove(current_config, old_state['config_entries'], retain_edited_keys=reset_model)
    new_config, entries = config_edit(current_config, keep_model)
    if entries or (old_state and old_state['config_entries']):
        changes[config_path] = new_config
    state = {'agent_existed': old_state.get('agent_existed') if old_state else read(agent_path) is not None, 'config_existed': old_state.get('config_existed') if old_state else read(config_path) is not None, 'agent_mode': old_state.get('agent_mode') if old_state else (stat.S_IMODE(agent_path.stat().st_mode) if agent_path.exists() else None), 'config_mode': old_state.get('config_mode') if old_state else (stat.S_IMODE(config_path.stat().st_mode) if config_path.exists() else None), 'version': (ROOT / 'VERSION').read_text().strip(), 'scope': scope, 'base': str(base), 'agent': str(agent_path), 'suffix': suffix, 'config': str(config_path), 'config_entries': entries, 'files': files, 'retired_modes': retired_modes}
    changes[state_path] = (json.dumps(state, indent=2, sort_keys=True) + '\n').encode()
    return state, changes, state_path


def plan_uninstall(scope: str, home: Path, workspace: Path) -> tuple[dict, dict[Path, bytes | None], Path]:
    base, state_path, config_path, skill_dir = targets(scope, home, workspace)
    raw = read(state_path)
    if raw is None:
        raise ValueError('no installation state')
    state = json.loads(raw)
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
    if state['config_entries']:
        changes[config] = config_remove(read(config), state['config_entries'])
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
            target_mode = 0o600 if path.name == '.ultra-optimized-install.json' else mode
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
    model = parser.add_mutually_exclusive_group()
    model.add_argument('--keep-model', action='store_true')
    model.add_argument('--reset-model', action='store_true', help='on upgrade, restore the workflow model defaults and record later model edits for uninstall')
    args = parser.parse_args(argv)
    if args.reset_model and args.command != 'install':
        parser.error('--reset-model requires install')
    home, workspace = args.codex_home.expanduser().resolve(), args.workspace.expanduser().resolve()
    try:
        if args.command == 'status':
            _, state_path, _, _ = targets(args.scope, home, workspace)
            raw = read(state_path)
            state = json.loads(raw) if raw else None
            print(json.dumps({'installed': bool(state), 'version': state.get('version') if state else None, 'scope': args.scope, 'base': str(home if args.scope == 'global' else workspace)}, indent=2))
        else:
            global READS
            _, state_path, _, _ = targets(args.scope, home, workspace)
            with target_lock(state_path.with_name(state_path.name + '.lock')):
                READS = {}
                try:
                    state, changes, _ = (plan_install(args.scope, home, workspace, args.keep_model, args.reset_model) if args.command == 'install' else plan_uninstall(args.scope, home, workspace))
                    apply(changes, state, args.command == 'uninstall')
                finally:
                    READS = None
            print(f'{args.command} complete: {args.scope}')
        return 0
    except (OSError, ValueError, UnicodeError, KeyError, RuntimeError, json.JSONDecodeError) as exc:
        print(f'error: {exc}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
