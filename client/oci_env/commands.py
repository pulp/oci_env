import json
import os
import pathlib
import subprocess

from oci_env.logger import logger
from oci_env.templates import profile_templates
from oci_env.utils import exit_if_failed, exit_with_error


def compose(args, client):
    logger.info(f'COMPOSE {args}')
    exit_if_failed(client.compose_command(args.command, interactive=True))


def exec(args, client):
    logger.info(f'EXEC {args}')
    exit_if_failed(client.exec(args.command, interactive=True, service=args.service))


def db(args, client):
    action = str(args.action[0])
    if action == 'reset':
        exit_if_failed(
            client.exec_container_script(
                "database_reset.sh",
                args=None,
                interactive=True)
        )
        client.poll(10, 5)

    elif action == 'snapshot':
        exit_if_failed(
            client.exec_container_script(
                "db_snapshot.sh",
                args=[args.filename, ],
                interactive=True)
        )

    elif action == 'restore':
        bash_args = [args.filename, ]
        if args.migrate:
            bash_args.append("1")
        exit_if_failed(
            client.exec_container_script(
                "db_restore.sh",
                args=bash_args,
                interactive=True)
        )
        client.poll(10, 5)

    else:
        raise Exception(f'db {args.action} not implemented')


def shell(args, client):
    cmd = []
    if args.shell == "bash":
        cmd = ["bash"]
    elif args.shell == "python":
        cmd = ["pulpcore-manager", "shell_plus"]
    elif args.shell == "db":
        cmd = ["pulpcore-manager", "dbshell"]
    else:
        exit_with_error("Unsupported shell")

    client.exec(cmd, interactive=True, privileged=args.privileged)


def test(args, client):
    pytest_args = list(args.args or [])
    if pytest_args and pytest_args[0] == "--":
        pytest_args = pytest_args[1:]

    test_script = f"install_{args.test}_requirements.sh"

    if args.plugin:
        exit_if_failed(
            client.exec_container_script(
                test_script,
                args=[args.plugin],
                privileged=args.privileged,
            ).returncode
        )
    else:
        for project in client.config["DEV_SOURCE_PATH"].split(":"):
            exit_if_failed(
                client.exec_container_script(
                    test_script,
                    args=[project],
                    privileged=args.privileged,
                ).returncode
            )

    if args.plugin:
        env = None
        if pytest_args and args.test != "lint":
            mounts = [
                (client.config["SRC_DIR"], "/src"),
                (client.path, "/opt/oci_env"),
            ]
            for entry in client.config.get("OCI_AGENT_PLUGIN_PATHS", "").split(","):
                plugin, separator, path = entry.partition("=")
                if separator:
                    mounts.append((path, f"/src/{plugin}"))
            host_paths = {
                (host_path, target)
                for source, target in mounts
                for host_path in (os.path.abspath(source), os.path.realpath(source))
            }
            env = {"OCI_ENV_TEST_PATHS": json.dumps([os.getcwd(), sorted(host_paths)])}
        exit_if_failed(
            client.exec_container_script(
                f"run_{args.test}_tests.sh",
                args=[args.plugin] + pytest_args,
                interactive=True,
                privileged=args.privileged,
                env=env,
            )
        )


def generate_client(args, client):
    if agent_id := client.config.get("OCI_AGENT_ID"):
        from oci_env.agent import agent_has_generator_copy

        if not agent_has_generator_copy(client.config["SRC_DIR"]):
            exit_with_error(
                f"pulp-openapi-generator was not copied when agent {agent_id!r} was created. "
                "Clone github.com/pulp/pulp-openapi-generator into the host source directory, "
                "then destroy and recreate the agent."
            )

    api_root = client.get_dynaconf_variable("API_ROOT")
    container_name = client.container_name(service="pulp")

    base_cmd = [
        "bash",
        os.path.join(client.path, "base", "local_scripts", "generate_client.sh"),
    ]

    if args.plugin:
        plugins = [args.plugin,]
    else:
        plugins = client.config["DEV_SOURCE_PATH"].split(":")

    env = {**os.environ, **client.config, "PULP_API_ROOT": api_root}

    for plugin in plugins:
        cmd = base_cmd + [plugin.replace("-", "_"), args.language, container_name, args.api_version]
        if args.is_verbose:
            print(f"Running local command: {' '.join(cmd)}")

        exit_if_failed(subprocess.run(cmd, env=env, cwd=client.path).returncode)

        if args.language == "python":
            exit_if_failed(
                client.exec_container_script(
                    "install_client.sh", args=[plugin.replace("-", "_")]
                ).returncode
            )


def pulpcore_manager(args, client):
    client.exec(["pulpcore-manager"] + args.command, interactive=True)


def profile(args, client):
    src_dir = client.config["SRC_DIR"]

    if args.action == "init":
        if args.plugin:
            profiles_dir = os.path.join(src_dir, args.plugin, "profiles")
            profile_name = f"{args.plugin}/{args.profile_name}"
        else:
            profiles_dir = os.path.join(client.path, "profiles")
            profile_name = args.profile_name

        new_profile_dir = os.path.join(profiles_dir, args.profile_name)

        pathlib.Path(profiles_dir).mkdir(exist_ok=True)

        try:
            pathlib.Path(new_profile_dir).mkdir(exist_ok=False)
        except FileExistsError:
            print(f"A profile already exists at {new_profile_dir}")
            exit_with_error(1)

        for template in profile_templates:
            with open(os.path.join(new_profile_dir, template["file"]), "x") as f:
                f.write(template["template"].format(profile_name=profile_name))

        print(f"New profile \"{profile_name}\" successfully created at: {new_profile_dir}")
        print(f"To use it set \"COMPOSE_PROFILE={profile_name}\"")

    elif args.action == "ls":
        plugins = []
        for f in os.listdir(src_dir):
            if os.path.isdir(os.path.join(src_dir, f)):
                plugins.append(f)

        for p in plugins:
            profile_dir = os.path.join(src_dir, p, "profiles")
            if not os.path.isdir(profile_dir):
                continue

            print(f"Plugin: {p}")
            for f in os.listdir(profile_dir):
                if os.path.isdir(os.path.join(profile_dir, f)):
                    if p == "oci_env":
                        print(f"  {f}")
                    else:
                        print(f"  {p}/{f}")

    elif args.action == "docs":
        if "/" in args.profile:
            plugin, profile = args.profile.split("/", maxsplit=1)
        else:
            plugin = "oci_env"
            profile = args.profile

        profile_path = os.path.join(src_dir, plugin, "profiles", profile)
        if not os.path.isdir(profile_path):
            exit_with_error(f"{args.profile} doesn't exist")

        try:
            with open(os.path.join(profile_path, "README.md"), "r")as f:
                print(f.read())
        except FileNotFoundError:
            exit_with_error(f"{args.profile} doesn't have a README.md")


def poll(args, client):
    client.poll(args.attempts, args.wait)


def phelper(args, client):
    if args.action in ("help", "status", "dbreset", "clean"):
        proc = client.exec(["bash", "-lc", f"p{args.action}"], shell=True)
        exit(proc.returncode)
    shortcuts = {"api": "pulpcore-api", "content": "pulpcore-content"}
    pcmd = [f"p{args.action}"]
    opts = set(args.services)
    for val in opts:
        if val in shortcuts:
            pcmd.append(shortcuts[val])
        elif val.startswith("worker"):
            # Support notation: 'worker', 'worker3', 'worker1-3'
            worker_range = [int(i) for i in val[len("worker"):].split("-") if i.isdigit()]
            if len(worker_range) == 1:
                worker_range.append(worker_range[0])
            elif len(worker_range) == 0:
                worker_range = [1, int(client.config.get("PULP_WORKERS", 2))]
            worker_range[1] += 1  # Increase outer bounds for range
            for i in range(*worker_range[:3]):
                pcmd.append(f"pulpcore-worker@{i}")
        else:
            pcmd.append(val)

    if args.action in {"start", "restart"}:
        if set(pcmd).intersection({"pulpcore-api", "pulpcore-content"}) and "nginx" not in opts:
            pcmd.append("nginx")
    cmd_str = " ".join(pcmd)
    print(f"{args.action.capitalize()}ing {pcmd[1:] or 'all services'}")
    proc = client.exec(["bash", "-lc", f'"{cmd_str}"'], shell=True)
    exit(proc.returncode)
