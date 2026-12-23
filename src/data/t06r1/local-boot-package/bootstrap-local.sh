#!/bin/sh
# R4A_V81_PACKAGE_ID=2142f061b68cefdc
# Stage a fixed local bundle into RAM. No SD access or monitor IPC at startup.
set -uf
umask 077
export PATH=/usr/bin:/bin:/sbin:/usr/sbin
BB=/bin/busybox
RAM=/tmp_bt
SOURCE=/tmp/a6400-film-boot-v15.tar
COPY=$RAM/r4a-v81-boot.copy
STAGE=$RAM/r4a-v81-boot-stage
LOCK=$RAM/r4a-v81-local-boot.lock
BOOTLOG=$RAM/r4a-v81-boot.log
BUNDLE_BYTES=593920
test -d "$RAM" && test ! -L "$RAM" || exit 1
# FW1.11: the Bluetooth stack may mount /tmp_bt as a 1 MiB tmpfs. Extend it
# (or replace it with a larger tmpfs) before staging the bundle in RAM.
if "$BB" grep -q " $RAM tmpfs " /proc/mounts 2>/dev/null; then
    "$BB" mount -o remount,size=8192k "$RAM" 2>/dev/null ||
        "$BB" mount -t tmpfs -o size=8192k tmpfs "$RAM" 2>/dev/null || true
else
    "$BB" mount -t tmpfs -o size=8192k tmpfs "$RAM" 2>/dev/null || true
fi
test ! -e "$BOOTLOG" && test ! -L "$BOOTLOG" || exit 1
if ! ( set -C; : > "$BOOTLOG" ) 2>/dev/null; then
    exit 1
fi
exec >> "$BOOTLOG" 2>&1 || exit 1
echo "R4A_V81_LOCAL_BOOT_BEGIN package=2142f061b68cefdc pid=$$ version=V8.1-FW111"
fail() { echo "R4A_V81_LOCAL_BOOT_FAIL stage=$1"; exit 1; }
hash_is() {
    test -f "$1" && test ! -L "$1" || return 1
    if hash_line=$("$BB" sha256sum "$1" 2>/dev/null); then
        test "${hash_line%% *}" = "$2"
        return $?
    fi
    hash_line=$(/usr/bin/openssl dgst -sha256 "$1" 2>/dev/null) || return 1
    test "${hash_line##* }" = "$2"
}
disabled() {
    test -e /tmp/disable_hook || test -e "$RAM/r4a-v81.DISABLE"
}
gate() {
    ! disabled && test -r /proc/mounts || return 1
    while read -r source target rest; do
        case "$source" in /dev/mmca*|/dev/mmcblk*) return 1;; esac
    done < /proc/mounts
}
phase() { { echo "phase=$1"; echo "pid=$$"; echo "package=2142f061b68cefdc"; } > "$LOCK/manifest"; }
if disabled; then echo R4A_V81_LOCAL_BOOT_DISABLED; exit 0; fi
gate || fail sd_linux_mounted
for path in "$COPY" "$STAGE" "$RAM/r4a-v81-runtime.lock"; do
    test ! -e "$path" && test ! -L "$path" || fail outstanding_operation_or_copy
done
hash_is "$SOURCE" 79080a52f631e0cf26703f05db693a4cca4eba45902320fdd09c7b76d817cb03 || fail local_bundle_pin
"$BB" mkdir "$LOCK" || fail existing_boot
phase local_copy || fail phase
# Noclobber prevents replacing a concurrently created file or symlink.
set -C
"$BB" cat "$SOURCE" > "$COPY" || fail local_copy
set +C
hash_is "$COPY" 79080a52f631e0cf26703f05db693a4cca4eba45902320fdd09c7b76d817cb03 || fail bundle_hash
byte_line=$("$BB" wc -c < "$COPY") || fail bundle_size
set -- $byte_line
test "$#" = 1 && test "$1" = "$BUNDLE_BYTES" || fail bundle_size
gate || fail extract_gate
"$BB" mkdir "$STAGE" || fail stage_directory
"$BB" tar -xf "$COPY" -C "$STAGE" || fail extract
hash_is "$STAGE/prepare.sh" 2ec7da2e874ea9dcc0192ec3aabd39eea2c0d01ec8057ae2f43701d012d3d857 || fail prepare_pin
phase prepare || fail phase
/bin/sh "$STAGE/prepare.sh"
prepare_rc=$?
if test "$prepare_rc" = 10; then echo R4A_V81_LOCAL_BOOT_DISABLED; exit 0; fi
test "$prepare_rc" = 0 || fail prepare
gate && hash_is "$RAM/r4a-v81-runtime-start.sh" 84669d847855dd99c59f53c3cce8c09fa8d170651de99e8f2a01dfebe4d1e2d8 || fail runtime_pin
hash_is "$COPY" 79080a52f631e0cf26703f05db693a4cca4eba45902320fdd09c7b76d817cb03 && "$BB" rm "$COPY" || fail archive_release
phase runtime || fail phase
echo "R4A_V81_LOCAL_BOOT_STAGED package=2142f061b68cefdc native_sd_read=0 raw_sd_mount=0"
exec /bin/sh "$RAM/r4a-v81-runtime-start.sh"
