#!/bin/bash
# FROG - start the field program at every power-on, for a git checkout.
# Same as  frog-service install  for a pipx/pip install. Run as the normal user, not with sudo:
#     bash install.sh
set -e
DIR="$(cd "$(dirname "$0")" && pwd)"
exec /usr/bin/python3 "$DIR/frog_service.py" install "$@"
