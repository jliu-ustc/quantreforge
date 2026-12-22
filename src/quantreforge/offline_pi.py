"""Harbor 0.28 Pi with installation exclusively from the audited runtime image."""

from shlex import quote

from harbor.agents.installed.pi import Pi
from harbor.environments.base import BaseEnvironment

PI_VERSION = "1.10.0"
NODE_VERSION = "v22.24.0"

# Pi.run sources this in a fresh shell. Keep Compose's selected pytest profile
# ahead of the shared interpreter without activating FX for market tasks.
_NVM_SH = """\
PATH="/opt/qb-env/bin:/usr/local/bin:$PATH"
case ":$PATH:" in
    *:/opt/fx/bin:*) PATH="/opt/fx/bin:$PATH" ;;
    *:/opt/fx-charts/bin:*) PATH="/opt/fx-charts/bin:$PATH" ;;
esac
export PATH="$HOME/.nvm/bin:$PATH"
"""


class OfflinePi(Pi):
    async def install(self, environment: BaseEnvironment) -> None:
        # Pi.run() sources this path even on machines that do not use nvm.
        # Create the command in this user's home, never mutate the sealed tree.
        if self.version() != PI_VERSION or self.mcp_servers:
            raise RuntimeError("Offline Pi requires version 1.10.0 and no MCP servers")
        await self.exec_as_agent(
            environment,
            command=(
                'set -eu; umask 077; test -n "$HOME"; '
                f'test "$(/usr/local/bin/node --version)" = {NODE_VERSION}; '
                'mkdir -p "$HOME/.nvm/bin"; '
                'ln -s /opt/qb-cli/pi/node_modules/.bin/pi "$HOME/.nvm/bin/pi"; '
                f"printf '%s' {quote(_NVM_SH)} > \"$HOME/.nvm/nvm.sh\"; "
                '. "$HOME/.nvm/nvm.sh"; '
                'test "$(command -v pi)" = "$HOME/.nvm/bin/pi"; '
                f'test "$(node --version)" = {NODE_VERSION}; '
                f'test "$(pi --version)" = {PI_VERSION}'
            ),
        )
