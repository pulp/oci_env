# Run Tests

## Lint

```bash
# Install lint requirements and run the linter for a specific plugin
oci-env test -p PLUGIN_NAME lint
```

## Unit

```bash
# Install unit test dependencies and run them for a plugin.
oci-env test -p PLUGIN_NAME unit
```

## Functional

Before functional tests can be run, you must clone `github.com/pulp/pulp-openapi-generator` into the parent directory:

```
.
├── (...)
├── oci_env
└── pulp-openapi-generator
```

```bash
# Generate and install clients for all plugins in DEV_SOURCE_PATH.
oci-env generate-client

# Install functional test requirements and run the tests
oci-env test -p PLUGIN_NAME functional
```

Bindings for specific plugins can be regenerated with `oci-env generate-client PLUGIN_NAME`.

Use `--language` parameter to specify the programming language the bindings should be generated for (default: python),
e.g. `oci-env generate-client -l ruby PLUGIN_NAME`.

## Select tests and pass pytest options

For unit, functional, and performance tests, pass pytest arguments after the suite
name. The `--` separator is optional.
With options alone, pytest runs the selected plugin's suite. Paths, node IDs,
and dotted module names replace the default suite and can be mixed in one run.

```bash
oci-env test -p pulpcore unit -- -k handler
oci-env test -p pulpcore unit -- pulpcore/tests/unit/content/test_handler.py -q
oci-env test -p pulpcore unit -- pulpcore.tests.unit.content.test_handler --collect-only
```

Relative container paths start at the selected plugin checkout. You can also
pass paths from a mounted host checkout, including an agent worktree selected
with `oci-env -a AGENT_ID`. Pytest option values, such as `--junitxml /tmp/results.xml`,
are passed through as written and interpreted inside the container.
For options registered in a suite's `conftest.py`, use a file or directory path
under that suite so pytest can load the conftest while parsing options.

## Remote Debugging

### Using `epdb`

1. Add "epdb" to the `functest_requirements.txt` file in your pulp_ansible checkout path.
2. Inside any functional test, add `import epdb; epdb.st()`.
3. Re-run `oci-env test -p pulp_ansible functional --capture=no`.

### Using PyCharm

1. Start the debugger server in PyCharm. When using `podman`, the hostname should be set to
   `host.containers.internal` hostname. `Docker` users should use `host.docker.internal` hostname. 
2. Add a break point to your Pythong code:
```
import pydevd_pycharm
pydevd_pycharm.settrace('host.containers.internal', port=3013, stdoutToServer=True, stderrToServer=True)`
```
3. Restart all services you need to pick up the code change by running `s6-svc -r /var/run/service/<service_name>`
4. Perform the action that should trigger the code to run.

### Caveat

Please note that `host.containers.internal` points to the wrong interface in `podman < 4.1`. When
using `podman < 4.1`, you need modify `/etc/hosts` inside the container running Pulp with the IP
address for the publicly facing network interface on the host.

