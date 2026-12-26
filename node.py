
import os
import sys
import time
import signal
import shutil
import subprocess
from datetime import datetime

# ==========================================
# CONFIGURATION
# ==========================================

REPO_URL = "https://github.com/yawnerss/new2"
REPO_DIR = "new2"

TOTAL_INSTANCES = 20
RUN_DURATION = 21000  # 5 hours 50 minutes

RESTART_DELAY = 5
INSTALL_RETRY_DELAY = 10
CLONE_RETRIES = 3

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

NVM_VERSION = "v0.39.7"
NODE_VERSION = "20"

# ==========================================
# LOGGING
# ==========================================

def log(message):
    print(
        f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] "
        f"{message}",
        flush=True
    )

# ==========================================
# COMMAND EXECUTION
# ==========================================

def execute(command, cwd=None, check=True, shell=False):
    return subprocess.run(
        command,
        cwd=cwd,
        check=check,
        shell=shell
    )

# ==========================================
# INSTALL BASE PACKAGES
# ==========================================

def install_packages():
    if shutil.which("apk"):
        log("Installing Alpine packages...")

        execute(["apk", "update"])
        execute(["apk", "upgrade", "--no-cache"])

        execute([
            "apk", "add", "--no-cache",
            "bash", "curl", "git",
            "nodejs", "npm", "build-base", "python3"
        ])

    elif shutil.which("apt-get"):
        log("Installing Debian/Ubuntu packages...")

        execute(["apt-get", "update"])

        execute([
            "apt-get", "install", "-y",
            "bash", "curl", "git",
            "build-essential", "python3",
            "nodejs", "npm"
        ])

    else:
        log("Unsupported package manager.")
        sys.exit(1)

# ==========================================
# INSTALL NVM
# ==========================================

def install_nvm():
    home = os.path.expanduser("~")
    nvm_dir = os.path.join(home, ".nvm")

    os.environ["NVM_DIR"] = nvm_dir

    if not os.path.exists(os.path.join(nvm_dir, "nvm.sh")):
        log("Installing NVM...")

        execute([
            "bash", "-c",
            f'curl -o- https://raw.githubusercontent.com/nvm-sh/nvm/{NVM_VERSION}/install.sh | bash'
        ])

    nvm_script = os.path.join(nvm_dir, "nvm.sh")

    if not os.path.exists(nvm_script):
        raise RuntimeError("NVM installation failed.")

    log("Installing Node.js...")

    execute([
        "bash", "-c",
        f'. "{nvm_script}" && nvm install {NODE_VERSION} && nvm use {NODE_VERSION}'
    ])

    return nvm_script

# ==========================================
# NODE ENVIRONMENT
# ==========================================

def get_node_environment(nvm_script):
    command = (
        f'. "{nvm_script}" && '
        f'nvm use {NODE_VERSION} >/dev/null && '
        'env -0'
    )

    result = subprocess.check_output(
        ["bash", "-c", command]
    )

    environment = os.environ.copy()

    for item in result.decode().split("\0"):
        if "=" in item:
            key, value = item.split("=", 1)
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
        log(f"Cloning repository: attempt {attempt}/{CLONE_RETRIES}")

        result = subprocess.run([
            "git", "clone", REPO_URL, REPO_DIR
        ])

        if result.returncode == 0:
            log("Repository cloned successfully.")
            return

        log("Clone failed.")

        if attempt < CLONE_RETRIES:
            time.sleep(5)

    raise RuntimeError("Unable to clone repository.")

# ==========================================
# INSTALL NODE DEPENDENCIES
# ==========================================

def install_dependencies(environment):
    log("Installing npm dependencies...")

    command = [
        "npm", "install",
        *PACKAGES
    ]

    result = subprocess.run(
        command,
        cwd=REPO_DIR,
        env=environment
    )

    return result.returncode == 0

# ==========================================
# START NODE APPLICATION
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
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()

            return None

        time.sleep(5)

    return process.returncode

# ==========================================
# MAIN RUNNER
# ==========================================

def run_instance(instance, nvm_script):
    log(f"========== INSTANCE {instance}/{TOTAL_INSTANCES} ==========")

    environment = get_node_environment(nvm_script)

    log(
        f"Node: {subprocess.check_output(['node', '--version'], env=environment).decode().strip()} | "
        f"npm: {subprocess.check_output(['npm', '--version'], env=environment).decode().strip()}"
    )

    clone_repository()

    os.chdir(os.path.dirname(os.path.abspath(__file__)))

    deadline = time.time() + RUN_DURATION

    while time.time() < deadline:

        log("Installing dependencies...")

        if not install_dependencies(environment):
            log("npm install failed. Retrying in 10 seconds.")
            time.sleep(INSTALL_RETRY_DELAY)
            continue

        exit_code = start_application(environment, deadline)

        remaining = int(deadline - time.time())

        if remaining <= 0:
            break

        if exit_code is None:
            break

        log(f"Node exited with code {exit_code}.")
        log(f"Restarting in {RESTART_DELAY} seconds.")
        log(f"Remaining: {remaining} seconds.")

        time.sleep(RESTART_DELAY)

    log(f"Instance {instance} finished.")

# ==========================================
# ENTRY POINT
# ==========================================

def main():
    print("=" * 55)
    print("             NODE APP RUNNER")
    print("=" * 55)

    if not shutil.which("git"):
        log("Git is missing.")
        sys.exit(1)

    install_packages()

    nvm_script = install_nvm()

    log("Starting instances...")

    for instance in range(1, TOTAL_INSTANCES + 1):
        run_instance(instance, nvm_script)

    log("All instances finished.")

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        log("Interrupted by user.")
