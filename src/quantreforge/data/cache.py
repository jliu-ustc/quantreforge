"""One fresh, private cache per build. Never update a previous build in place."""

import tempfile
from pathlib import Path


def new_cache(dest: Path | None, project: Path) -> Path:
    if dest is not None and dest.is_symlink():
        raise FileExistsError("choose a fresh, non-linked cache directory")
    target = (
        Path.home() / ".cache/quantreforge/synthetic" if dest is None else dest
    ).resolve()
    checkout = project.resolve(strict=True)
    # On case-insensitive volumes resolve() may preserve the caller's spelling.
    # Check the actual directory identities before creating even the first parent.
    for ancestor in (target, *target.parents):
        try:
            if ancestor.samefile(checkout):
                raise ValueError("build public data outside the checkout")
        except FileNotFoundError:
            continue
    if dest is None:
        target.mkdir(mode=0o700, parents=True, exist_ok=True)
        return Path(tempfile.mkdtemp(prefix="build-", dir=target))
    target.mkdir(mode=0o700, parents=True, exist_ok=False)
    return target
