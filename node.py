
from __future__ import print_function

import os
import sys
import time
import shutil
import subprocess
from datetime import datetime

# ==========================================
# CONFIGURATION
# ==========================================

REPO_URL = "https://github.com/yawnerss/new2"
REPO_DIR = "new2"

RUN_DURATION = 21000
RESTART_DELAY = 5
INSTALL_RETRY_DELAY = 10
CLONE_RETRIES = 3

NVM_VERSION = "v0.39.7"
NODE_VERSION = "20"

PACKAGES = [
    "axios",
    "express",
    "set-cookie-parser",
    "socks",
    "random-useragent",
    "hpack",
    "colors@1.4.0",
    "yargs",
    "yargs/yargs"
]

# ==========================================
# LOGGING
# ==========================================

def log(message):
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print("[{}] {}".format(timestamp, message))
    sys.stdout.flush()


# ==========================================
# COMMAND CHECK
# ==========================================

def has_command(command):
    if os.name == "nt":
        check = "where"
    else:
        check = "command"

    if check == "where":
        return subprocess.call(
            ["where", command],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE
        ) == 0

    return subprocess.call(
        ["sh", "-c", "command -v {} >/dev/null 2>&1".format(command)]
    ) == 0


# ==========================================
# COMMAND EXECUTION
# ==========================================

def execute(command, cwd=None, env=None):
    log("Executing: {}".format(" ".join(command)))

    return subprocess.call(
        command,
        cwd=cwd,
        env=env
    )


# ==========================================
# INSTALL BASE PACKAGES
# ==========================================

def install_packages():

    if has_command("apk"):

        log("Installing Alpine packages...")

        execute(["apk", "update"])
        execute(["apk", "upgrade", "--no-cache"])

        execute([
            "apk", "add", "--no-cache",
            "bash", "curl", "git",
            "nodejs", "npm",
            "build-base", "python3"
        ])

    elif has_command("apt-get"):

        log("Installing Debian packages...")

        execute(["apt-get", "update"])

        execute([
            "apt-get", "install", "-y",
            "bash", "curl", "git",
            "build-essential",
            "python3", "nodejs", "npm"
        ])

    elif has_command("pkg"):

        log("Installing Termux packages...")

        execute(["pkg", "update", "-y"])

        execute([
            "pkg", "install", "-y",
            "bash", "curl", "git",
            "nodejs", "python"
        ])

    else:
        log("No supported package manager detected.")


# ==========================================
# INSTALL NVM
# ==========================================

def install_nvm():

    home = os.path.expanduser("~")
    nvm_dir = os.path.join(home, ".nvm")
    nvm_script = os.path.join(nvm_dir, "nvm.sh")

    if not os.path.isfile(nvm_script):

        log("Installing NVM...")

        command = (
            "curl -o- https://raw.githubusercontent.com/"
            "nvm-sh/nvm/{}/install.sh | bash"
        ).format(NVM_VERSION)

        execute(["bash", "-c", command])

    if not os.path.isfile(nvm_script):
        raise Exception("NVM installation failed.")

    log("Installing Node.js {}...".format(NODE_VERSION))

    command = (
        '. "{}" && nvm install {} && nvm use {}'
    ).format(nvm_script, NODE_VERSION, NODE_VERSION)

    if execute(["bash", "-c", command]) != 0:
        raise Exception("Node.js installation failed.")

    return nvm_script


# ==========================================
# NODE ENVIRONMENT
# ==========================================

def get_node_environment(nvm_script):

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
        raise Exception("Unable to load Node.js environment.")

    if not isinstance(output, str):
        output = output.decode("utf-8", "replace")

    environment = os.environ.copy()

    for line in output.splitlines():

        if "=" in line:

            key, value = line.split("=", 1)
            environment[key] = value

    return environment


# ==========================================
# CLONE REPOSITORY
# ==========================================

def clone_repository():

    if os.path.isdir(REPO_DIR):

        log("Repository already exists.")
        return

    for attempt in range(1, CLONE_RETRIES + 1):

        log("Cloning repository: {}/{}".format(
            attempt, CLONE_RETRIES
        ))

        result = execute([
            "git", "clone", REPO_URL, REPO_DIR
        ])

        if result == 0:
            log("Repository cloned successfully.")
            return

        log("Clone failed. Retrying in 5 seconds.")
        time.sleep(5)

    raise Exception("Unable to clone repository.")


# ==========================================
# INSTALL NPM DEPENDENCIES
# ==========================================

def install_dependencies(environment):

    log("Installing npm dependencies...")

    command = ["npm", "install"] + PACKAGES

    result = execute(
        command,
        cwd=REPO_DIR,
        env=environment
    )

    return result == 0


# ==========================================
# RUN NODE APPLICATION
# ==========================================

def start_application(environment, deadline):

    log("Starting node index.js...")

    process = subprocess.Popen(
        ["node", "index.js"],
        cwd=REPO_DIR,
        env=environment
    )

    while process.poll() is None:

        if time.time() >= deadline:

            log("Deadline reached. Stopping application.")

            process.terminate()

            try:
                process.wait()
            except Exception:
                process.kill()

            return None

        time.sleep(5)

    return process.returncode


# ==========================================
# MAIN RUNNER
# ==========================================

def run_application(nvm_script):

    environment = get_node_environment(nvm_script)

    node_version = subprocess.check_output(
        ["node", "--version"],
        env=environment
    ).strip()

    npm_version = subprocess.check_output(
        ["npm", "--version"],
        env=environment
    ).strip()

    log("Node version: {}".format(node_version))
    log("NPM version: {}".format(npm_version))

    clone_repository()

    deadline = time.time() + RUN_DURATION

    while time.time() < deadline:

        log("Installing dependencies...")

        if not install_dependencies(environment):

            log("NPM installation failed.")
            time.sleep(INSTALL_RETRY_DELAY)
            continue

        exit_code = start_application(
            environment,
            deadline
        )

        if exit_code is None:
            break

        remaining = int(deadline - time.time())

        if remaining <= 0:
            break

        log("Node exited with code {}.".format(exit_code))
        log("Remaining time: {} seconds.".format(remaining))
        log("Restarting in {} seconds.".format(RESTART_DELAY))

        time.sleep(RESTART_DELAY)

    log("Execution finished.")


# ==========================================
# ENTRY POINT
# ==========================================

def main():

    print("=" * 50)
    print("          NODE APP RUNNER")
    print("=" * 50)

    if not has_command("git"):
        log("Git is not installed.")
        return

    install_packages()

    nvm_script = install_nvm()

    run_application(nvm_script)


if __name__ == "__main__":

    try:
        main()

    except KeyboardInterrupt:
        log("Stopped by user.")

    except Exception as error:
        log("ERROR: {}".format(error))
