# backup

`backup.sh` makes a dated `tar.gz` of a folder and keeps the newest few.

    ./backup.sh [-n KEEP] [-i IGNORE_FILE] [-l LOG_FILE] SOURCE_DIR DEST_DIR

Example, from cron every night:

    ./backup.sh -n 14 ~/projects/website /Volumes/backup/website

- The archive is `DEST_DIR/<source folder name>-YYYYmmdd-HHMMSS.tar.gz`; inside, all paths start
  with the source folder name. `DEST_DIR` is created when it is not there.
- `-n KEEP` (default 7): after a run only the newest KEEP archives of this folder stay in
  `DEST_DIR`. Other files in `DEST_DIR` are never touched.
- `-i IGNORE_FILE`: patterns to leave out, see `backupignore.example`. Without `-i`, the file
  `.backupignore` in the source folder is used if it is there.
- `-l LOG_FILE` (default `DEST_DIR/backup.log`): one line is appended per run.

`backup.py` is a Python port with the same arguments and behaviour (Python 3 standard library
only). It also has `--dry-run`, which prints what would be archived and removed and changes nothing:

    python3 backup.py --dry-run -n 14 ~/projects/website /Volumes/backup/website

Exit code 0 on success, 1 when the source folder or ignore file is missing, 2 on bad arguments.
