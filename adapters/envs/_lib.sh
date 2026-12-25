# Shared steps for the environment scripts in this directory. Source it, do not run it.
#
# Each <env>.sh builds one environment at $TWASR_ENVS/<env> with uv and installs twasr into it,
# so `twasr run` can import the adapter and the model library side by side.
#
#   TWASR_ENVS  where environments go (default: ~/.local/share/twasr/envs). They are large:
#               point it at a disk with room. uv's cache and the Pythons it downloads are kept
#               there too, so nothing lands in the home directory.

set -euo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
ENVS_SRC="$REPO/adapters/envs"
TWASR_ENVS="${TWASR_ENVS:-${XDG_DATA_HOME:-$HOME/.local/share}/twasr/envs}"
export UV_CACHE_DIR="${UV_CACHE_DIR:-$TWASR_ENVS/.uv-cache}"
export UV_PYTHON_INSTALL_DIR="${UV_PYTHON_INSTALL_DIR:-$TWASR_ENVS/.python}"
export UV_LINK_MODE="${UV_LINK_MODE:-hardlink}"

# make_env NAME PYTHON_VERSION: create $TWASR_ENVS/NAME from scratch and set ENV_DIR and PY.
make_env() {
	ENV_NAME="$1"
	ENV_DIR="$TWASR_ENVS/$1"
	PY="$ENV_DIR/bin/python"
	mkdir -p "$TWASR_ENVS"
	uv venv --python "$2" --allow-existing "$ENV_DIR"
}

# install_locked [UV_PIP_ARGS...]: install exactly the versions pinned in <env>.txt.
# <env>.txt is compiled from <env>.in with compile_lock; edit the .in, never the .txt.
install_locked() {
	uv pip install --python "$PY" -r "$ENVS_SRC/$ENV_NAME.txt" "$@"
}

# compile_lock [UV_PIP_ARGS...]: resolve <env>.in into the fully pinned <env>.txt.
compile_lock() {
	(cd "$REPO" && uv pip compile --python "$PY" "adapters/envs/$ENV_NAME.in" -o "adapters/envs/$ENV_NAME.txt" \
		--custom-compile-command "bash adapters/envs/$ENV_NAME.sh --compile" "$@")
}

# clone_pinned URL COMMIT NAME: check a vendor repository out at one commit in $ENV_DIR/src/NAME.
clone_pinned() {
	local dir="$ENV_DIR/src/$3"
	if [ ! -d "$dir/.git" ]; then
		mkdir -p "$ENV_DIR/src"
		git clone --quiet "$1" "$dir"
	fi
	git -C "$dir" fetch --quiet origin "$2" 2>/dev/null || true
	git -C "$dir" checkout --quiet --detach "$2"
}

# install_twasr: put this repository's twasr into the environment. Its own dependencies are left
# out: `twasr run` and `twasr validate` need only the standard library, and the scorer's pins
# must not fight the model's.
install_twasr() {
	uv pip install --python "$PY" --no-deps --reinstall-package taiwan-asr-benchmark "$REPO"
	"$ENV_DIR/bin/twasr" --version
}
