import base64
import datetime
import json
import os
import pathlib
import re
import subprocess
import sys
import tempfile
from dataclasses import dataclass


PUBLIC_KEY = base64.b64decode('oRNtHpVY9vrLd2zzNabRMhbpLxpvLPYRzgeq2GQ26fo=')
ED25519_PUBLIC_KEY_PREFIX = bytes.fromhex('302a300506032b6570032100')
AUTHOR_NAME = 'mino-idot'
AUTHOR_EMAIL = '364079692+mino-idot@users.noreply.github.com'


@dataclass(frozen=True)
class SignedConfig:
    version: int
    payload: bytes
    raw: bytes


def verify(raw, directory, *, require_current=True):
    envelope = json.loads(raw)
    if not isinstance(envelope, dict) or set(envelope) != {'payload', 'signature'}:
        raise ValueError('A signed configuration envelope is required.')
    payload = base64.b64decode(envelope['payload'], validate=True)
    signature = base64.b64decode(envelope['signature'], validate=True)
    (directory / 'key.der').write_bytes(ED25519_PUBLIC_KEY_PREFIX + PUBLIC_KEY)
    (directory / 'payload.bin').write_bytes(payload)
    (directory / 'signature.bin').write_bytes(signature)
    result = subprocess.run(
        ['openssl', 'pkeyutl', '-verify', '-pubin', '-keyform', 'DER',
         '-inkey', directory / 'key.der', '-rawin', '-in', directory / 'payload.bin',
         '-sigfile', directory / 'signature.bin'],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    if result.returncode:
        raise ValueError('Configuration signature verification failed.')

    document = json.loads(payload)
    version = document['version']
    expires = datetime.datetime.fromisoformat(document['expiresAt'].replace('Z', '+00:00'))
    if (
        type(version) is not int or version < 1 or expires.tzinfo is None
        or not isinstance(document['config'], dict)
    ):
        raise ValueError('Configuration metadata is invalid.')
    if require_current and expires <= datetime.datetime.now(datetime.timezone.utc):
        raise ValueError('The selected configuration has expired.')
    return SignedConfig(version, payload, raw)


def clone(url, branch, directory):
    subprocess.run(['git', 'clone', '--quiet', '--depth', '1', '--branch', branch, url, directory], check=True)
    return directory


def check_version(candidate, repo, directory):
    published = verify((repo / 'config.json').read_bytes(), directory, require_current=False)
    if candidate.version < published.version:
        raise ValueError('The selected configuration would roll back a published version.')
    if candidate.version == published.version and candidate.payload != published.payload:
        raise ValueError('This version already exists with a different signed payload.')


def commit_config(repo, candidate, message):
    config_path = repo / 'config.json'
    if config_path.read_bytes() == candidate.raw:
        return False
    config_path.write_bytes(candidate.raw)
    subprocess.run(['git', '-C', repo, 'add', '--', 'config.json'], check=True)
    identity = dict(os.environ, GIT_AUTHOR_NAME=AUTHOR_NAME, GIT_AUTHOR_EMAIL=AUTHOR_EMAIL,
                    GIT_COMMITTER_NAME=AUTHOR_NAME, GIT_COMMITTER_EMAIL=AUTHOR_EMAIL)
    subprocess.run(['git', '-C', repo, 'commit', '--quiet', '-m', message], check=True, env=identity)
    return True


def push(repo, url, branch, auth, *, dry_run=False):
    if not auth:
        raise ValueError('A project push credential is missing.')
    settings = dict(os.environ, GIT_CONFIG_COUNT='2',
                    GIT_CONFIG_KEY_0=f'http.{url}.extraHeader',
                    GIT_CONFIG_VALUE_0=f'Authorization: Basic {auth}',
                    GIT_CONFIG_KEY_1='http.followRedirects', GIT_CONFIG_VALUE_1='false')
    args = ['git', '-C', repo, 'push']
    if dry_run:
        args.append('--dry-run')
    subprocess.run([*args, 'origin', f'HEAD:refs/heads/{branch}'], check=True, env=settings)


def main():
    event = json.loads(pathlib.Path(os.environ['GITHUB_EVENT_PATH']).read_text())
    inputs = event['inputs']
    operation = os.environ.get('CONFIG_OPERATION') or inputs['operation']
    source_url = os.environ['SOURCE_URL']
    source_auth = base64.b64encode(f'x-access-token:{os.environ["SOURCE_PUSH_TOKEN"]}'.encode()).decode()
    print(f'::add-mask::{source_auth}', flush=True)

    with tempfile.TemporaryDirectory() as temporary:
        directory = pathlib.Path(temporary)
        published = clone(source_url, 'main', directory / 'published')
        if operation == 'stage':
            text = inputs.get('signed_config', '').strip()
            if not text:
                raise ValueError('Paste the contents of the signed configuration file to stage it.')
            envelope = json.loads(text)
            candidate = verify((json.dumps(envelope, indent=2) + '\n').encode(), directory)
            check_version(candidate, published, directory)
            staging = clone(source_url, 'staging', directory / 'staging')
            check_version(candidate, staging, directory)
            message = 'Stage signed configuration'
            source_commit = inputs.get('source_commit')
            if source_commit is not None:
                if not re.fullmatch('[0-9a-f]{40}', source_commit):
                    raise ValueError('Expected an initial configuration commit SHA.')
                message += f'\n\nInitial-config-commit: {source_commit}'
            if commit_config(staging, candidate, message):
                push(staging, source_url, 'staging', source_auth)
                print(f'Staged signed version {candidate.version}.')
            else:
                print(f'Signed version {candidate.version} is already staged.')
            return

        if operation not in ('verify', 'publish'):
            raise ValueError('Choose stage, verify or publish.')
        selected = published / 'config.json' if operation == 'verify' else pathlib.Path(sys.argv[1])
        candidate = verify(selected.read_bytes(), directory)
        check_version(candidate, published, directory)
        sourcecraft_token = os.environ['SOURCECRAFT_TOKEN']
        sourcecraft_auth = ''
        if sourcecraft_token:
            sourcecraft_auth = base64.b64encode(f'git:{sourcecraft_token}'.encode()).decode()
            print(f'::add-mask::{sourcecraft_auth}', flush=True)
        targets = (
            ('GitFlic', os.environ['GITFLIC_URL'], os.environ['GITFLIC_PUSH_AUTH']),
            ('SourceCraft', os.environ['SOURCECRAFT_URL'], sourcecraft_auth),
        )
        changed_mirrors = []
        for name, url, auth in targets:
            mirror = clone(url, 'main', directory / name)
            if operation == 'verify':
                if not auth:
                    raise ValueError(f'{name} push credential is missing.')
                current = verify((mirror / 'config.json').read_bytes(), directory)
                if current.payload != candidate.payload:
                    raise ValueError(f'{name} differs from the current signed GitHub configuration.')
                subprocess.run(
                    ['git', '-C', mirror, '-c', f'user.name={AUTHOR_NAME}', '-c',
                     f'user.email={AUTHOR_EMAIL}', 'commit', '--quiet', '--allow-empty',
                     '-m', 'Check configuration mirror access'],
                    check=True,
                )
                push(mirror, url, 'main', auth, dry_run=True)
                print(f'{name}: signed version {current.version} and push access verified.')
                continue
            check_version(candidate, mirror, directory)
            if commit_config(mirror, candidate, 'Sync signed configuration'):
                if not auth:
                    raise ValueError(f'{name} push credential is missing.')
                changed_mirrors.append((mirror, url, auth))

        if operation == 'verify':
            return

        for mirror, url, auth in changed_mirrors:
            push(mirror, url, 'main', auth, dry_run=True)
        if commit_config(published, candidate, 'Publish signed configuration'):
            push(published, source_url, 'main', source_auth)
        for mirror, url, auth in changed_mirrors:
            push(mirror, url, 'main', auth)
            print(f'{mirror.name} synchronized signed version {candidate.version}.')
        print(f'Signed version {candidate.version} is current on GitHub, GitFlic and SourceCraft.')


if __name__ == '__main__':
    try:
        main()
    except (ValueError, TypeError, KeyError, AttributeError, subprocess.CalledProcessError) as error:
        sys.exit(f'Configuration operation failed: {error}')
