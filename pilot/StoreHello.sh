#!/bin/sh
# Name: Store Hello
# Author: Primitive Kindle Catalog
# DontUseFBInk
# PrimitiveUSBLease
# Wake: redraw
[ "${PRIMITIVE_LAUNCHER:-0}" = 1 ] && trap '' USR1
launcher=${KL_DIR:-/mnt/us/launcher}
export PRIMITIVE_APP_DIR="${launcher%/*}/store-hello"
bin="$PRIMITIVE_APP_DIR/bin/store-hello"
if [ -n "${KL_NATIVE_APP_RUN:-}" ]; then
    cp "$bin" "$KL_NATIVE_APP_RUN/run" && chmod 755 "$KL_NATIVE_APP_RUN/run" || exit 1
    exec "$KL_NATIVE_APP_RUN/run"
fi
exec "$bin"
