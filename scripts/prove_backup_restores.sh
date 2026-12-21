#!/usr/bin/env bash
# Prove the pre-deploy backup can actually be restored.  (ALV-720)
#
# Run INSIDE the backend container, fed on stdin by the deploy workflow:
#   docker compose exec -T backend bash -s < scripts/prove_backup_restores.sh
#
# Why this exists.  The deploy's backup step calls its output "the rollback
# point".  For months that was not true: our image's MariaDB 11.8 client writes
# a NOTE_VERBOSITY line that the 10.8 server cannot read, so a plain restore of
# our own dump stopped at line 23 and restored ZERO tables.  Nobody knew,
# because nobody had ever restored one.  It was found by reading, not by
# failing.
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

# NOTE_VERBOSITY is filtered out because the dump client is newer than the
# server - ALV-720, and section 3.2 of docs/runbooks/2026-09-production-release.md,
# which documents this same command as the rollback step.
#
# WHEN THE SERVER MOVES TO 10.11 LTS: delete the filter on the next line first.
# If this check still passes without it, the workaround is no longer needed
# anywhere, and the runbook section can go too.
gzip -dc "$DUMP" | grep -v NOTE_VERBOSITY | $MY "$SCRATCH"

N=$($MY -N -B -e "select count(*) from information_schema.tables where table_schema='$SCRATCH'")
echo "tables restored: $N"
if [ "$N" -lt "$MIN_TABLES" ]; then
  echo "::error::The pre-deploy backup did NOT restore ($N tables, expected at least $MIN_TABLES). The rollback point is not real. Stopping before anything changes."
  exit 1
fi
echo "the backup restores cleanly - the rollback point is real"
