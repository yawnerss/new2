
from __future__ import print_function

import os
import sys
import time
import subprocess
from datetime import datetime

REPO_URL = "https://github.com/yawnerss/new2"
REPO_DIR = "new2"

RUN_DURATION = 21000
RESTART_DELAY = 5
INSTALL_RETRY_DELAY = 10
CLONE_RETRIES = 3

NVM_VERSION = "v0.39.7"
NODE_VERSION = "20"

PACKAGES = [
    "axios", "express", "set-cookie-parser",
    "socks", "random-useragent", "hpack",
    "colors@1.4.0", "yargs", "yargs/yargs"
]


def execute(command, cwd=None, env=None):
    return subprocess.call(
        command,
        cwd=cwd,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE
    )


def has_command(command):
    return subprocess.call(
        ["sh", "-c", "command -v {} >/dev/null 2>&1".format(command)]
    ) == 0


def install_packages():
    if has_command("apk"):
        execute(["apk", "update"])
        execute(["apk", "upgrade", "--no-cache"])
        execute([
            "apk", "add", "--no-cache",
            "bash", "curl", "git", "nodejs",
            "npm", "build-base", "python3"
        ])

    elif has_command("apt-get"):
        execute(["apt-get", "update"])
        execute([
            "apt-get", "install", "-y",
            "bash", "curl", "git",
            "build-essential", "python3",
            "nodejs", "npm"
        ])

    elif has_command("pkg"):
        execute(["pkg", "update", "-y"])
        execute([
            "pkg", "install", "-y",
            "bash", "curl", "git", "nodejs", "python"
        ])


def install_nvm():
    home = os.path.expanduser("~")
    nvm_dir = os.path.join(home, ".nvm")
    nvm_script = os.path.join(nvm_dir, "nvm.sh")

    if not os.path.isfile(nvm_script):
        command = (
            "curl -o- https://raw.githubusercontent.com/"
            "nvm-sh/nvm/{}/install.sh | bash"
        ).format(NVM_VERSION)

        if execute(["bash", "-c", command]) != 0:
            raise Exception("NVM installation failed")

    if not os.path.isfile(nvm_script):
        raise Exception("NVM script missing")

    command = (
        '. "{}" && nvm install {} && nvm use {}'
    ).format(nvm_script, NODE_VERSION, NODE_VERSION)

    if execute(["bash", "-c", command]) != 0:
        raise Exception("Node installation failed")

    return nvm_script


def get_environment(nvm_script):
    command = (
        '. "{}" && nvm use {} >/dev/null && env'
    ).format(nvm_script, NODE_VERSION)

    process = subprocess.Popen(
        ["bash", "-c", command],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE
    )

    output, error = process.communicate()

    if process.returncode != 0:
        raise Exception("Node environment failed")

    if not isinstance(output, str):
        output = output.decode("utf-8", "replace")

    environment = os.environ.copy()

    for line in output.splitlines():
        if "=" in line:
            key, value = line.split("=", 1)
            environment[key] = value

    return environment


def clone_repository():
    if os.path.isdir(REPO_DIR):
        return

    for attempt in range(CLONE_RETRIES):
        result = execute([
            "git", "clone", REPO_URL, REPO_DIR
        ])

        if result == 0:
            return

        time.sleep(5)

    raise Exception("Git clone failed")


def install_dependencies(environment):
    command = ["npm", "install"] + PACKAGES

    return execute(
        command,
        cwd=REPO_DIR,
        env=environment
    ) == 0


def run_application(environment, deadline):
    process = subprocess.Popen(
        ["node", "index.js"],
        cwd=REPO_DIR,
        env=environment,
        stdout=subprocess.DEVNULL if hasattr(subprocess, "DEVNULL") else open(os.devnull, "w"),
        stderr=subprocess.DEVNULL if hasattr(subprocess, "DEVNULL") else open(os.devnull, "w")
    )

    while process.poll() is None:
        if time.time() >= deadline:
            process.terminate()

            try:
                process.wait()
            except Exception:
                process.kill()

            return None

        time.sleep(5)

    return process.returncode


def main():
    if not has_command("git"):
        raise Exception("Git unavailable")

    install_packages()

    nvm_script = install_nvm()
    environment = get_environment(nvm_script)

    clone_repository()

    deadline = time.time() + RUN_DURATION

    while time.time() < deadline:
        if not install_dependencies(environment):
            time.sleep(INSTALL_RETRY_DELAY)
            continue

        result = run_application(environment, deadline)

        if result is None:
            break

        if time.time() + RESTART_DELAY >= deadline:
            break

        time.sleep(RESTART_DELAY)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
    except Exception:
        sys.exit(1)
