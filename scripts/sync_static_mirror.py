"""Keep a static endpoint on the latest approved, signed client configuration."""
import argparse
import os
from pathlib import Path
import tempfile
from urllib.request import urlopen

from config_feed import verify


SOURCE = 'https://raw.githubusercontent.com/mino-idot/mino-client-config/main/config.json'
MAX_BYTES = 1024 * 1024


def synchronize(destination, *, check):
    with urlopen(SOURCE, timeout=15) as response:
        raw = response.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError('The signed configuration is larger than 1 MiB.')

    with tempfile.TemporaryDirectory() as temp:
        directory = Path(temp)
        candidate = verify(raw, directory)
        if destination.exists():
            previous = verify(destination.read_bytes(), directory, require_current=False)
            if candidate.version < previous.version:
                raise ValueError('The upstream version is older than the local version.')
            if candidate.version == previous.version:
                if candidate.payload != previous.payload:
                    raise ValueError('The same version already has a different signed payload.')
                print(f'Signed version {candidate.version} is current.')
                return

        if check:
            print(f'Signed version {candidate.version} is ready to synchronize.')
            return

        pending = tempfile.NamedTemporaryFile(
            dir=destination.parent, prefix=f'.{destination.name}.', delete=False,
        )
        try:
            with pending:
                pending.write(candidate.raw)
                pending.flush()
                os.fchmod(pending.fileno(), 0o644)
                os.fsync(pending.fileno())
            os.replace(pending.name, destination)
        finally:
            Path(pending.name).unlink(missing_ok=True)
        print(f'Synchronized signed version {candidate.version}.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('destination', type=Path)
    parser.add_argument('--check', action='store_true', help='Verify without writing.')
    args = parser.parse_args()
    synchronize(args.destination, check=args.check)
