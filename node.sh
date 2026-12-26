
#!/usr/bin/env bash

set +e

# ==========================================
# CONFIGURATION
# ==========================================

REPO_URL="https://github.com/yawnerss/new2"
REPO_DIR="new2"

RUN_DURATION=21000
RESTART_DELAY=5
INSTALL_RETRY_DELAY=10
CLONE_RETRIES=3

NVM_VERSION="v0.39.7"
NODE_VERSION="20"

PACKAGES=(
    axios
    express
    set-cookie-parser
    socks
    random-useragent
    hpack
    colors@1.4.0
    yargs
    yargs/yargs
)

# ==========================================
# INSTALL SYSTEM PACKAGES
# ==========================================

if command -v apk >/dev/null 2>&1; then
    apk update
    apk upgrade --no-cache
    apk add --no-cache bash curl git nodejs npm build-base python3

elif command -v apt-get >/dev/null 2>&1; then
    apt-get update
    apt-get install -y bash curl git nodejs npm build-essential python3

elif command -v pkg >/dev/null 2>&1; then
    pkg update -y
    pkg install -y bash curl git nodejs python
fi

# ==========================================
# INSTALL NVM
# ==========================================

export NVM_DIR="$HOME/.nvm"

if [ ! -s "$NVM_DIR/nvm.sh" ]; then
    curl -fsSL \
        "https://raw.githubusercontent.com/nvm-sh/nvm/${NVM_VERSION}/install.sh" \
        | bash
fi

[ -s "$NVM_DIR/nvm.sh" ] || exit 1

. "$NVM_DIR/nvm.sh"

# ==========================================
# INSTALL NODE.JS
# ==========================================

nvm install "$NODE_VERSION" || exit 1
nvm use "$NODE_VERSION" || exit 1

# ==========================================
# CLONE REPOSITORY
# ==========================================

if [ ! -d "$REPO_DIR" ]; then

    ATTEMPT=1

    while [ "$ATTEMPT" -le "$CLONE_RETRIES" ]; do

        if git clone "$REPO_URL" "$REPO_DIR"; then
            break
        fi

        ATTEMPT=$((ATTEMPT + 1))
        sleep 5
    done

    [ -d "$REPO_DIR" ] || exit 1
fi

cd "$REPO_DIR" || exit 1

# ==========================================
# EXECUTION DEADLINE
# ==========================================

DEADLINE=$(( $(date +%s) + RUN_DURATION ))

# ==========================================
# INSTALL AND RUN
# ==========================================

while [ "$(date +%s)" -lt "$DEADLINE" ]; do

    npm install "${PACKAGES[@]}"

    if [ "$?" -ne 0 ]; then
        sleep "$INSTALL_RETRY_DELAY"
        continue
    fi

    node index.js &
    APP_PID=$!

    while kill -0 "$APP_PID" 2>/dev/null; do

        if [ "$(date +%s)" -ge "$DEADLINE" ]; then
            kill "$APP_PID" 2>/dev/null
            wait "$APP_PID" 2>/dev/null
            exit 0
        fi

        sleep 5
    done

    wait "$APP_PID"
    EXIT_CODE=$?

    REMAINING=$(( DEADLINE - $(date +%s) ))

    [ "$REMAINING" -le 0 ] && break

    sleep "$RESTART_DELAY"

done

exit 0
