#!/usr/bin/env bash
# Prove the pre-deploy backup can actually be restored.  (ALV-720)
#
# Run INSIDE the backend container, fed on stdin by the deploy workflow:
#   docker compose exec -T backend bash -s < scripts/prove_backup_restores.sh
#
# Why this exists.  The deploy's backup step calls its output "the rollback
# point".  For months that was not true: our image's MariaDB 11.8 client wrote
# a NOTE_VERBOSITY line that the then-pinned 10.8 server could not read, so a
# plain restore of our own dump stopped at line 23 and restored ZERO tables.
# Nobody knew, because nobody had ever restored one.  It was found by reading,
# not by failing.
#
# That particular fault is now fixed at the root: dev and production both run
# MariaDB 10.11.20, which has note_verbosity, so the line reads fine and this
# script no longer strips anything.  Proven on 24 Dec 2026 against production's
# own 10.11.20 server: tft.alvoraa.co restored unfiltered (1061 tables) and
# dtc.alvoraa.co restored unfiltered (1042 tables, 85786 punches), and a
# deliberately truncated dump restored 2 tables and failed this check.
#
# So the backup is now rehearsed on every deploy, before anything changes.  The
# smallest dump this run just wrote is restored into a throwaway database and
# its tables are counted.  Too few means the dump is not a rollback point, and
# the deploy stops while the old code is still live.
#
# This catches far more than the version gap: a changed dump flag, a truncated
# file, a full disk, a credential that stopped working.  Any of those used to
# surface only on the night we needed the backup.
#
# It picks the SMALLEST dump on purpose - on production that is
# tft.alvoraa.co, about 3 MB, so the rehearsal costs seconds.  Proving the path
# works matters; proving it on the largest site does not.
set -euo pipefail

MIN_TABLES=${MIN_TABLES:-100}
cd /home/frappe/frappe-bench/sites

# Only the dumps this run just wrote, smallest first.
DUMP=$(find . -name '*-database.sql.gz' -mmin -60 -printf '%s %p\n' | sort -n | head -1 | cut -d' ' -f2-)
if [ -z "${DUMP:-}" ]; then
  echo "::error::No database dump was written in the last hour - the backup step produced nothing to roll back to."
  exit 1
fi
echo "rehearsing a restore of: $DUMP"

SCRATCH="restore_check_$$"
MY="mariadb -h mariadb -uroot -p$DB_ROOT_PASSWORD"
cleanup() { $MY -e "DROP DATABASE IF EXISTS \`$SCRATCH\`" >/dev/null 2>&1 || true; }
trap cleanup EXIT

$MY -e "CREATE DATABASE \`$SCRATCH\`"

# The dump goes in whole, with nothing stripped out of it.  Until 24 Dec 2026
# this line filtered out a NOTE_VERBOSITY line that the old 10.8 server could
# not read - see the history note in the header.  Both servers now run 10.11.20
# and read it fine, so the filter is gone and the rehearsal tests the real file.
gzip -dc "$DUMP" | $MY "$SCRATCH"

N=$($MY -N -B -e "select count(*) from information_schema.tables where table_schema='$SCRATCH'")
echo "tables restored: $N"
if [ "$N" -lt "$MIN_TABLES" ]; then
  echo "::error::The pre-deploy backup did NOT restore ($N tables, expected at least $MIN_TABLES). The rollback point is not real. Stopping before anything changes."
  exit 1
fi
echo "the backup restores cleanly - the rollback point is real"
