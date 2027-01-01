#!/usr/bin/env bash
# Encrypted backups, the deletion list kept outside the database, and restores.
#   backup.sh loop      back up on a schedule and rehearse a restore every week
#   backup.sh backup    one backup now
#   backup.sh journal   copy the list of deletion requests out of the database now
#   backup.sh offsite   note in the database what the offsite service has sent away
#   backup.sh drill     restore the newest backup into a throwaway PostgreSQL in this container
#   backup.sh restore   restore into a NEW, empty database server; see ops/recovery.md
#   backup.sh library   archive the folder of books and exams, if a file in it changed
#   backup.sh library-restore   check an archive of that folder, then write it out as a tar stream
set -euo pipefail
umask 077
store=${BACKUP_DIR:-/backup}
secrets=${SECRETS_DIR:-/run/secrets}
host=${DB_HOST:-postgres}
keep_days=${BACKUP_KEEP_DAYS:-7}
interval=${BACKUP_INTERVAL_SECONDS:-900}
drill_interval=${DRILL_INTERVAL_SECONDS:-604800}
work=${BACKUP_WORK_DIR:-/tmp}
sql_dir=${TUVI_SQL_DIR:-/opt/tuvi}
export GNUPGHOME="$work/gnupg" PGCONNECT_TIMEOUT=5
mkdir -p "$GNUPGHOME"
for number in "$keep_days" "$interval" "$drill_interval"; do
    [[ $number =~ ^[1-9][0-9]{0,8}$ ]] || { echo "Invalid schedule" >&2; exit 2; }
done

now() { date -u +%Y-%m-%dT%H:%M:%SZ; }
log() { printf '{"timestamp":"%s","service":"backup","event":"%s"}\n' "$(now)" "$1"; }
crypt() {
    gpg --batch --quiet --no-tty --pinentry-mode loopback \
        --passphrase-file "$secrets/backup_key" "$@"
}
as_backup() { PGPASSWORD=$(<"$secrets/backup") "$@"; }
source_sql() {
    as_backup psql -XAtq -v ON_ERROR_STOP=1 -h "$host" -U tuvi_backup -d tuvi "$@"
}
newest() { find "$store" -maxdepth 1 -name 'tuvi-*.dump.gpg' -printf '%f\n' | sort | tail -1; }

# Every fact comes from this script, so the values are safe inside the statement.
record() { # kind started ok bytes detail
    source_sql -v kind="$1" -v started="$2" -v ok="$3" -v bytes="$4" -v detail="$5" <<'SQL'
SELECT tuvi.record_backup_run(:'kind', :'started', :'ok', :'bytes', :'detail');
SQL
}

# Deletions requested after a backup are not inside it. This list is merged, never shortened,
# and holds identifiers only.
# Run it as a child process: inside a condition bash would ignore a failed step.
journal() {
    local fresh="$store/.deletions.new" list="$store/deletions.csv"
    local id='[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}'
    source_sql -c "COPY (SELECT id,owner_id,requested_at FROM tuvi.profile_deletions) TO STDOUT CSV" \
        > "$work/deletions.db"
    touch "$list"
    sort -u "$list" "$work/deletions.db" > "$fresh"
    # A full disk or a lost connection must not replace the good list with a shorter one.
    if grep -Evq "^$id,$id,[0-9]{4}-[0-9: .+-]+$" "$fresh" ||
        (($(wc -l < "$fresh") < $(wc -l < "$list"))) ||
        [[ -s $fresh && $(tail -c 1 "$fresh" | od -An -tx1) != " 0a" ]]; then
        echo "The deletion list is incomplete; keeping the previous one" >&2
        return 1
    fi
    sync "$fresh"
    mv "$fresh" "$list"
}

backup() {
    local name started size
    started=$(now)
    name="tuvi-$(date -u +%Y%m%dT%H%M%SZ).dump.gpg"
    # account_test_mail holds plaintext codes, so tuvi_backup cannot read it.
    as_backup pg_dump -h "$host" -U tuvi_backup -d tuvi -n tuvi \
        --exclude-table=tuvi.account_test_mail -Fc |
        crypt --yes --symmetric --cipher-algo AES256 -o "$store/.partial"
    # A file that cannot be decrypted and read to its last block is not a backup. Reading only
    # the list of contents would skip the data and break the pipe on any real database.
    crypt --decrypt "$store/.partial" | { pg_restore -f /dev/null && cat > /dev/null; }
    sync "$store/.partial"
    mv "$store/.partial" "$store/$name"
    journal
    size=$(stat -c %s "$store/$name")
    record backup "$started" true "$size" "$name"
    find "$store" -maxdepth 1 -name 'tuvi-*.dump.gpg' -mmin "+$((keep_days * 1440))" ! -name "$name" -delete
    log backup_ok
}

# The offsite service has no database access. It leaves one line in a volume this one can read.
offsite() {
    local report="${OFFSITE_STATE_DIR:-}/last-ok" started name bytes seen
    [[ -n ${OFFSITE_STATE_DIR:-} && -s $report ]] || return 0
    read -r started name bytes < "$report"
    [[ $started =~ ^[0-9T:Z-]{20}$ && $name =~ ^tuvi-[0-9TZ]+\.dump\.gpg$ && $bytes =~ ^[0-9]{1,15}$ ]] ||
        { echo "The offsite report is unreadable" >&2; return 1; }
    # Once per archive, so an old report never looks like a new copy.
    seen=$(source_sql -v name="$name" <<'SQL'
SELECT count(*) FROM tuvi.backup_runs WHERE kind='offsite' AND detail=:'name';
SQL
    )
    if [[ $seen == 0 ]]; then record offsite "$started" true "$bytes" "$name"; fi
}

# Apply the deletion list to a copy nobody else can reach yet. Prints what to record.
fill() { # psql command...
    {
        echo "CREATE TEMP TABLE deletion_journal(id uuid, owner_id uuid, requested_at timestamptz);"
        echo "COPY pg_temp.deletion_journal FROM STDIN CSV;"
        cat "$store/deletions.csv"
        echo '\.'
        cat <<'SQL'
\set QUIET on
SELECT 'reapplied=' || reapplied || ' staff_revoked=' || staff_revoked FROM tuvi.close_restore();
DO $$ BEGIN
    IF EXISTS (SELECT FROM tuvi.profiles p JOIN pg_temp.deletion_journal j USING (id))
        OR EXISTS (SELECT FROM tuvi.profiles WHERE deleted_at IS NOT NULL)
        OR EXISTS (SELECT FROM tuvi.account_sessions)
    THEN RAISE EXCEPTION 'Deleted data or old sessions are still present';
    END IF;
END $$;
-- A link that was taken back after the backup must not open again.
DELETE FROM tuvi.shares;
-- A backup may be older than these tables.
DO $$ BEGIN
    -- A circle may have been left or closed after the backup. No list says which, so every one
    -- closes and the reason is kept. Its open invitations stop working with it.
    IF to_regclass('tuvi.circles') IS NOT NULL THEN
        UPDATE tuvi.circles SET closed_at = clock_timestamp(), closed_reason = 'restore'
            WHERE closed_at IS NULL;
        UPDATE tuvi.circle_members SET invite_hash = NULL WHERE invite_hash IS NOT NULL;
    END IF;
    -- Nor does any list say who used a code after the backup, so no code gives xu a second time.
    IF to_regclass('tuvi.vouchers') IS NOT NULL THEN
        UPDATE tuvi.vouchers SET closed_at = clock_timestamp() WHERE closed_at IS NULL;
    END IF;
    -- A Google account that was taken off after the backup must not open the door again. Everybody
    -- links it anew, with the password or a letter for a new one.
    IF to_regclass('tuvi.google_identities') IS NOT NULL THEN
        DELETE FROM tuvi.google_identities;
    END IF;
END $$;
SELECT 'accounts=' || (SELECT count(*) FROM tuvi.accounts)
    || ' profiles=' || (SELECT count(*) FROM tuvi.profiles)
    || ' revision=' || (SELECT version_num FROM tuvi.alembic_version);
SQL
    } | "$@" -XAtq --single-transaction -v ON_ERROR_STOP=1 -f - | paste -sd' '
}

load() { # psql-connection-flags...
    # bootstrap.sql made an empty schema; the archive brings its own with owners and grants.
    psql -Xq -v ON_ERROR_STOP=1 "$@" -d tuvi -c "DROP SCHEMA tuvi"
    crypt --decrypt "$store/$name" |
        { pg_restore --exit-on-error --single-transaction "$@" -d tuvi && cat > /dev/null; }
}

drill() {
    local name started data socket detail
    started=$(now)
    name=$(newest)
    [[ -n $name && -s $secrets/backup_key ]] || { echo "No backup to rehearse" >&2; return 1; }
    data="$work/drill/data" socket="$work/drill"
    rm -rf "$work/drill"
    mkdir -p "$socket"
    # A private server: socket only, no network listener, deleted afterwards.
    initdb -D "$data" -U postgres --auth-local=trust --auth-host=reject -E UTF8 --no-locale \
        > /dev/null
    trap 'pg_ctl -D "$work/drill/data" -s -m immediate stop 2>/dev/null; rm -rf "$work/drill"' EXIT
    pg_ctl -D "$data" -s -w -l "$socket/log" \
        -o "-k $socket -c listen_addresses='' -c fsync=off" start 9>&-
    psql -Xq -h "$socket" -U postgres -d postgres -c "CREATE DATABASE tuvi"
    psql -Xq -v ON_ERROR_STOP=1 -h "$socket" -U postgres -d tuvi -f "$sql_dir/bootstrap.sql"
    load -h "$socket" -U postgres
    detail=$(fill psql -h "$socket" -U postgres -d tuvi)
    # The service role must work on the copy, with its normal rights only.
    [[ $(psql -XAtq -h "$socket" -U tuvi_api -d tuvi -c "SELECT count(*) FROM tuvi.rule_channel") == 1 ]] ||
        { echo "The restored copy has no serving rule set" >&2; return 1; }
    record drill "$started" true "$(stat -c %s "$store/$name")" "$detail"
    log drill_ok
}

restore() {
    local name started detail
    started=$(now)
    name=${1:-$(newest)}
    [[ $name =~ ^tuvi-[0-9TZ]+\.dump\.gpg$ && -f $store/$name && -f $store/deletions.csv ]] ||
        { echo "Backup or deletion list not found" >&2; return 1; }
    PGPASSWORD=$(<"$secrets/postgres")
    export PGPASSWORD
    local admin=(-h "$host" -U postgres)
    if [[ $(psql -XAtq "${admin[@]}" -d tuvi \
        -c "SELECT count(*) FROM information_schema.tables WHERE table_schema='tuvi'") != 0 ]]; then
        echo "Refusing: the target already has data. Restore into a new server." >&2
        return 1
    fi
    # Closed until the deletion list has been applied. A failure leaves it closed.
    psql -Xq -v ON_ERROR_STOP=1 "${admin[@]}" -d tuvi \
        -c "REVOKE CONNECT ON DATABASE tuvi FROM tuvi_api, tuvi_worker, tuvi_backup"
    load "${admin[@]}"
    detail=$(fill psql "${admin[@]}" -d tuvi)
    psql -Xq -v ON_ERROR_STOP=1 "${admin[@]}" -d tuvi \
        -c "GRANT CONNECT ON DATABASE tuvi TO tuvi_api, tuvi_worker, tuvi_backup"
    unset PGPASSWORD
    record restore "$started" true "$(stat -c %s "$store/$name")" "$detail"
    echo "Restored $name: $detail"
}

# The folder of books and exams is neither in Git nor in the database. The name of an archive
# carries a mark of every file name and byte in it: the same mark is the same library.
newest_library() { find "$store" -maxdepth 1 -name 'library-*.tar.gpg' -printf '%f\n' | sort | tail -1; }
mark() { LC_ALL=C sort -z | sha256sum | head -c 16; }
library_mark() { # archive. Reads it to its last block and writes nothing to disk.
    crypt --decrypt "$1" |
        tar -x --to-command='printf "%s  %s\0" "$(sha256sum | head -c 64)" "$TAR_FILENAME"' | mark
}

library() {
    local folder=${LIBRARY_DIR:-} partial="$store/.library" other want name
    [[ -n $folder && -d $folder ]] || { echo "LIBRARY_DIR must name a folder" >&2; return 1; }
    cd "$folder"
    # An unmounted disk looks like an empty folder. It must not become the newest archive.
    [[ -n $(find . -type f -print -quit) ]] || { echo "The library holds no file" >&2; return 1; }
    # A link would be kept without what it points to, and only a restore would tell.
    other=$(find . ! -type f ! -type d -print -quit)
    [[ -z $other ]] || { echo "The library holds neither a file nor a folder: $other" >&2; return 1; }
    want=$(find . -type f -exec sha256sum -z {} + | mark)
    name=$(newest_library)
    # An archive that cannot be opened any more, damaged or under an old key, is replaced too.
    if [[ $name != *-"$want".tar.gpg || $(library_mark "$store/$name") != "$want" ]]; then
        name="library-$(date -u +%Y%m%dT%H%M%SZ)-$want.tar.gpg"
        tar -cf - . | crypt --yes --symmetric --cipher-algo AES256 -o "$partial"
        [[ $(library_mark "$partial") == "$want" ]] ||
            { echo "The library changed while it was packed, or cannot be read back" >&2; return 1; }
        sync "$partial"
        mv "$partial" "$store/$name"
        # Two stay here. The bucket keeps every one.
        find "$store" -maxdepth 1 -name 'library-*.tar.gpg' | sort | head -n -2 | xargs -r rm --
        log library_ok
    fi
    touch "$store/.library-ok"
}

# The receiver unpacks the stream: it knows where, and the files become its own.
library_restore() {
    local name=${1:-$(newest_library)}
    [[ $name =~ ^library-[0-9TZ]+-([0-9a-f]{16})\.tar\.gpg$ && -f $store/$name ]] ||
        { echo "Library archive not found" >&2; return 1; }
    # The whole of it before the first byte leaves.
    [[ $(library_mark "$store/$name") == "${BASH_REMATCH[1]}" ]] ||
        { echo "$name is damaged or was made with another key" >&2; return 1; }
    crypt --decrypt "$store/$name"
    echo "Restored $name" >&2
}

attempt() { # Run in a child so set -e still applies, and record a failure if possible.
    local started
    started=$(now)
    if ! "$BASH" "$0" "$1"; then
        log "$1_failed"
        record "$1" "$started" false 0 "" 2>/dev/null || log record_failed
        return 1
    fi
}

loop() {
    local last_backup=0 last_drill=0 last_library=0 clock
    trap 'exit 0' TERM INT
    log started
    while true; do
        clock=$(date +%s)
        if ((clock - last_backup >= interval)); then
            # Try again in a minute after a failure instead of waiting a full interval.
            attempt backup && last_backup=$clock && touch "$store/.last-ok"
        else
            "$BASH" "$0" journal || log journal_failed
        fi
        "$BASH" "$0" offsite || log offsite_report_failed
        if [[ -n ${LIBRARY_DIR:-} ]] && ((clock - last_library >= 86400)); then
            "$BASH" "$0" library || log library_failed
            last_library=$clock
        fi
        if ((last_backup > 0 && clock - last_drill >= drill_interval)); then
            attempt drill || true
            last_drill=$clock
        fi
        sleep 60 &
        wait $!
    done
}

# One at a time, also across containers on the same volume. The schedule and a person may both
# start a backup, and they share the partial file, the list and the rehearsal directory.
alone() {
    exec 9> "$store/.lock"
    flock -w 900 9 || { echo "Another backup task is still running" >&2; exit 1; }
}

case ${1:-} in
    loop) loop ;;
    backup | drill | journal | offsite | library) alone; "$1" ;;
    restore) alone; restore "${2:-}" ;;
    library-restore) alone; library_restore "${2:-}" ;;
    *) echo "Usage: backup.sh loop|backup|journal|offsite|drill|library" >&2
        echo "       backup.sh restore|library-restore [file]" >&2; exit 2 ;;
esac
