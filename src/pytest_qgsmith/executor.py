import json
import subprocess

from .profiles import Profile


class ProcessingExecutor:
    """Execute plugin algorithms in the profile's default QGIS installation."""

    def __init__(self, profile: Profile):
        self.profile = profile

    def _execute(self, *args: str, payload: str = "") -> str:
        with self.profile.use():
            env = self.profile.environment()
            env["QGIS_CUSTOM_CONFIG_PATH"] = str(self.profile.root)
            result = subprocess.run(
                ["qgis_process", *args],
                input=payload,
                text=True,
                cwd=self.profile.root,
                env=env,
                timeout=60,
                capture_output=True,
                check=True,
            )
            return result.stdout

    def enable(self, plugin_id: str) -> None:
        """Enable the installed plugin for subsequent CLI processes."""
        self._execute("plugins", "enable", plugin_id)

    def algorithms(self) -> set[str]:
        """Return all available algorithm identifiers, including provider prefixes."""
        providers = json.loads(self._execute("--json", "list"))["providers"]
        return {
            key for provider in providers.values() for key in provider["algorithms"]
        }

    def run(self, algorithm_id: str, parameters: dict) -> dict:
        """Send inputs through stdin and return the algorithm's output mapping.

        :raises subprocess.CalledProcessError: If qgis_process exits unsuccessfully.
        """
        payload = json.dumps({"inputs": parameters}, allow_nan=False)
        response = self._execute("--json", "run", algorithm_id, "-", payload=payload)
        return json.loads(response)["results"]
