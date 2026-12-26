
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
# INSTALL SYSTEM PACKAGES
# ==========================================

def install_packages():

    if shutil.which("apk") if hasattr(shutil, "which") else False:
        execute(["apk", "update"])
        execute(["apk", "upgrade", "--no-cache"])

        execute([
            "apk", "add", "--no-cache",
            "bash", "curl", "git",
            "nodejs", "npm",
            "build-base", "python3"
        ])

    elif os.path.exists("/usr/bin/apt-get"):
        execute(["apt-get", "update"])

        execute([
            "apt-get", "install", "-y",
            "bash", "curl", "git",
            "build-essential", "python3",
            "nodejs", "npm"
        ])

    else:
        log("Package manager not detected.")


# ==========================================
# INSTALL NVM
# ==========================================

def install_nvm():

    home = os.path.expanduser("~")
    nvm_dir = os.path.join(home, ".nvm")

    if not os.path.exists(os.path.join(nvm_dir, "nvm.sh")):

        log("Installing NVM...")

        command = (
            "curl -o- https://raw.githubusercontent.com/"
            "nvm-sh/nvm/{}/install.sh | bash"
        ).format(NVM_VERSION)

        execute(["bash", "-c", command])

    nvm_script = os.path.join(nvm_dir, "nvm.sh")

    if not os.path.exists(nvm_script):
        raise Exception("NVM installation failed.")

    log("Installing Node.js {}".format(NODE_VERSION))

    command = (
        '. "{}" && nvm install {} && nvm use {}'
    ).format(nvm_script, NODE_VERSION, NODE_VERSION)

    execute(["bash", "-c", command])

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
        stdout=subprocess.PIPE
    )

    output = process.communicate()[0]

    environment = os.environ.copy()

    if not isinstance(output, str):
        output = output.decode("utf-8", "replace")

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
        return True

    for attempt in range(1, CLONE_RETRIES + 1):

        log("Cloning attempt {}/{}".format(
            attempt, CLONE_RETRIES
        ))

        result = execute([
            "git", "clone", REPO_URL, REPO_DIR
        ])

        if result == 0:
            log("Repository cloned successfully.")
            return True

        log("Clone failed.")

        if attempt < CLONE_RETRIES:
            time.sleep(5)

    raise Exception("Unable to clone repository.")


# ==========================================
# INSTALL DEPENDENCIES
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
# INSTANCE RUNNER
# ==========================================

def run_instance(nvm_script):

    log("Starting Node application.")

    environment = get_node_environment(nvm_script)

    log("Node: {}".format(
        subprocess.check_output(
            ["node", "--version"],
            env=environment
        ).strip()
    ))

    log("npm: {}".format(
        subprocess.check_output(
            ["npm", "--version"],
            env=environment
        ).strip()
    ))

    clone_repository()

    deadline = time.time() + RUN_DURATION

    while time.time() < deadline:

        log("Installing dependencies...")

        if not install_dependencies(environment):

            log("npm installation failed. Retrying.")

            time.sleep(INSTALL_RETRY_DELAY)
            continue

        exit_code = start_application(
            environment,
            deadline
        )

        remaining = int(deadline - time.time())

        if remaining <= 0:
            break

        if exit_code is None:
            break

        log("Application exited: {}".format(exit_code))

        log("Restarting in {} seconds.".format(
            RESTART_DELAY
        ))

        time.sleep(RESTART_DELAY)

    log("Runner finished.")


# ==========================================
# MAIN
# ==========================================

def main():

    print("=" * 50)
    print("         UNIVERSAL NODE APP RUNNER")
    print("=" * 50)

    if not shutil.which("git") if hasattr(shutil, "which") else not os.system("git --version > /dev/null 2>&1") == 0:
        log("Git is not installed.")
        return

    install_packages()

    nvm_script = install_nvm()

    run_instance(nvm_script)


if __name__ == "__main__":

    try:
        main()

    except KeyboardInterrupt:
        log("Stopped by user.")

    except Exception as error:
        log("ERROR: {}".format(error))
