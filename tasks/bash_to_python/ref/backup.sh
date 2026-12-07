#!/bin/bash
# backup.sh - archive a folder into DEST_DIR as <folder name>-YYYYmmdd-HHMMSS.tar.gz
#
# usage: backup.sh [-n KEEP] [-i IGNORE_FILE] [-l LOG_FILE] SOURCE_DIR DEST_DIR
#   -n KEEP         keep only the newest KEEP archives of this folder in DEST_DIR (default 7)
#   -i IGNORE_FILE  patterns to leave out, one per line; blank lines and # comments are skipped
#                   (default: SOURCE_DIR/.backupignore, if that file is there)
#   -l LOG_FILE     append one line per run to this file (default: DEST_DIR/backup.log)
set -euo pipefail

usage() {
  echo "usage: backup.sh [-n KEEP] [-i IGNORE_FILE] [-l LOG_FILE] SOURCE_DIR DEST_DIR" >&2
  exit 2
}

keep=7
ignore_file=""
log_file=""
while getopts "n:i:l:h" opt; do
  case "$opt" in
    n) keep="$OPTARG" ;;
    i) ignore_file="$OPTARG" ;;
    l) log_file="$OPTARG" ;;
    *) usage ;;
  esac
done
shift $((OPTIND - 1))
[ $# -eq 2 ] || usage

case "$keep" in
  ''|*[!0-9]*|0) echo "backup: -n needs a number, 1 or more" >&2; exit 2 ;;
esac

src="${1%/}"     # tab completion likes to add a slash
dest="${2%/}"
[ -d "$src" ] || { echo "backup: source folder not found: $src" >&2; exit 1; }
src="$(cd "$src" && pwd)"
name="$(basename "$src")"

if [ -z "$ignore_file" ] && [ -f "$src/.backupignore" ]; then
  ignore_file="$src/.backupignore"
fi
if [ -n "$ignore_file" ] && [ ! -f "$ignore_file" ]; then
  echo "backup: ignore file not found: $ignore_file" >&2
  exit 1
fi

excludes=()
if [ -n "$ignore_file" ]; then
  while IFS= read -r line || [ -n "$line" ]; do
    line="${line%$'\r'}"
    case "$line" in ''|'#'*) continue ;; esac
    excludes+=(--exclude "$line")
  done < "$ignore_file"
fi

mkdir -p "$dest"
[ -n "$log_file" ] || log_file="$dest/backup.log"
archive="$dest/$name-$(date +%Y%m%d-%H%M%S).tar.gz"

# members are stored as <folder name>/...; COPYFILE_DISABLE keeps macOS ._ files out
COPYFILE_DISABLE=1 tar -czf "$archive" ${excludes[@]+"${excludes[@]}"} -C "$(dirname "$src")" "$name"
files="$(tar -tzf "$archive" | grep -vc '/$' || true)"

# retention: only our own dated archives count; the glob sorts by name = by date, oldest first
archives=()
for f in "$dest/$name"-*.tar.gz; do
  case "$(basename "$f")" in
    "$name"-[0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9]-[0-9][0-9][0-9][0-9][0-9][0-9].tar.gz)
      [ -f "$f" ] && archives+=("$f") ;;
  esac
done
removed=0
while [ $(( ${#archives[@]} - removed )) -gt "$keep" ]; do
  rm -f "${archives[$removed]}"
  removed=$((removed + 1))
done

echo "$(date '+%Y-%m-%d %H:%M:%S') OK $(basename "$archive") files=$files removed=$removed" >> "$log_file"
echo "created $archive ($files files, removed $removed old)"
