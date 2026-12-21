"""Build synthetic Public Track inputs offline, without requesting credentials."""

import argparse
from pathlib import Path

from quantreforge.prepare import canonical

from .build import build_synthetic


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["synthetic"])
    parser.add_argument("--project-root", type=Path, default=Path.cwd())
    parser.add_argument(
        "--dest", type=Path, help="fresh cache directory outside the project"
    )
    args = parser.parse_args(argv)
    try:
        root, pin = build_synthetic(args.project_root, args.dest)
    except (OSError, KeyError, TypeError, ValueError) as exc:
        parser.error(f"synthetic build failed: {exc}")
    print(
        canonical(
            {
                "track": "public",
                "source": "synthetic",
                "QB_DATA_DIR": str(root),
                "QB_MANIFEST_SHA256": pin,
            }
        ).decode(),
        end="",
    )


if __name__ == "__main__":
    main()
