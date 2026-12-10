#!/bin/sh
# Start TankIQ on macOS or Linux (or Git Bash on Windows): one command from a
# fresh clone.
#
#   ./start.sh                (add --no-browser to not open the browser)
#
# Needs Docker, running. The first time, it creates .env with a random
# database password; then it builds and starts the app and opens it in the
# browser. Press "Try the demo" there to look around with three years of data.
# Stop with: docker compose down   (your data stays; add -v to delete it too)
set -eu
cd "$(dirname "$0")"

if ! command -v docker >/dev/null 2>&1; then
  echo "Docker is not installed. Get it at https://docs.docker.com/get-docker/" >&2
  exit 1
fi
if ! docker info >/dev/null 2>&1; then
  echo "Docker is installed but not running: start it, wait for it, and run this again." >&2
  exit 1
fi

if [ ! -f .env ]; then
  # A random 64-character hex password (hex: safe inside the database URL)
  if command -v openssl >/dev/null 2>&1; then
    password=$(openssl rand -hex 32)
  else
    password=$(od -An -tx1 -N32 /dev/urandom | tr -d ' \n')
  fi
  # Copy .env.example, filling in the password (and dropping Windows line ends)
  awk -v pw="$password" '{ sub(/\r$/, "") }
    /^POSTGRES_PASSWORD=[[:space:]]*$/ { print "POSTGRES_PASSWORD=" pw; next }
    { print }' .env.example > .env
  echo "Created .env with a random database password."
fi

echo "Building and starting TankIQ (the first time takes a few minutes)..."
if ! docker compose up -d --build --wait --remove-orphans; then
  echo >&2
  echo "Is something else using port 80? See also: docker compose logs" >&2
  exit 1
fi

echo
echo "  TankIQ is running at http://localhost"
echo "  Press \"Try the demo\" to look around with three years of sample data."
echo "  API docs: http://localhost:8000/docs"
echo "  Stop it with: docker compose down"
echo

# Open the browser where there is a way to (nothing happens otherwise)
if [ "${1:-}" = "--no-browser" ]; then
  :
elif command -v open >/dev/null 2>&1; then
  open http://localhost
elif command -v xdg-open >/dev/null 2>&1; then
  xdg-open http://localhost >/dev/null 2>&1 || true
elif command -v start >/dev/null 2>&1; then
  start http://localhost
fi
