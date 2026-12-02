"""Use the selected suite when pytest receives no positional targets."""

import json
import os
import sys
from pathlib import Path

import pytest


class TestSelection:
    def __init__(self, suite):
        self.suite = suite
        cwd, mounts = json.loads(os.environ.get("OCI_ENV_TEST_PATHS", "[null, []]"))
        self.host_cwd = cwd
        self.mounts = sorted(
            [(Path(host), Path(container)) for host, container in mounts],
            key=lambda mount: len(mount[0].parts),
            reverse=True,
        )

    def targets(self, targets):
        return [self.container_target(target) for target in targets] or [self.suite]

    def container_target(self, target):
        path, separator, node_id = target.partition("::")
        if not self.mounts:
            return target
        host_path = Path(os.path.normpath(os.path.join(self.host_cwd, path)))
        for host_root, container_root in self.mounts:
            if host_path.is_relative_to(host_root):
                mapped = container_root / host_path.relative_to(host_root)
                if Path(path).is_absolute() or mapped.exists():
                    return f"{mapped}{separator}{node_id}"
                break
        return target

    @pytest.hookimpl(tryfirst=True)
    def pytest_load_initial_conftests(self, early_config, parser, args):
        # Load conftests for the mapped targets before the final argument parse.
        # That parse can recognize additional options registered by conftests.
        options = parser.parse_known_args(args)
        early_config.known_args_namespace.file_or_dir = self.targets(
            options.file_or_dir
        )

    @pytest.hookimpl(tryfirst=True)
    def pytest_configure(self, config):
        # Pytest has parsed plugin options and their values at this point.
        config.args = self.targets(config.getoption("file_or_dir"))


def pytest_addoption(pluginmanager):
    pluginmanager.register(TestSelection(os.environ["OCI_ENV_TEST_SUITE"]))


if __name__ == "__main__":
    suite, *args = sys.argv[1:]
    # xdist starts fresh pytest processes with the original arguments and environment.
    # Make this module and the checkout importable in both the controller and workers.
    search_paths = [str(Path(__file__).resolve().parent), os.getcwd()]
    if pythonpath := os.environ.get("PYTHONPATH"):
        search_paths.append(pythonpath)
    os.environ["PYTHONPATH"] = os.pathsep.join(search_paths)
    os.environ["OCI_ENV_TEST_SUITE"] = suite
    sys.path.insert(1, os.getcwd())
    sys.exit(pytest.main(["-p", "run_pytest", "--pyargs", *args]))
