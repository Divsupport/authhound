# bring_home.sh - run this on your Mac once a week. It copies the newest backup from the server.
SERVER="root@191.45.15.9"
FOLDER="${FOLDER:-$HOME/AuthHound-backups}"      # outside the project, so it never goes to GitHub
cd "$(dirname "$0")" || exit 1
mkdir -p "$FOLDER" && chmod 700 "$FOLDER"
NEWEST="$(ssh "$SERVER" 'ls -t /opt/authhound/backups/*.dump | head -1')"
if [ -z "$NEWEST" ]; then echo "I found no backup on the server."; exit 1; fi
COPY="$FOLDER/$(basename "$NEWEST")"
scp -pq "$SERVER:$NEWEST" "$COPY" || { echo "The copy did not arrive."; exit 1; }
chmod 600 "$COPY"
# can the database read it? This only looks: it changes nothing. Docker must be open
if docker compose exec -T db pg_restore --list < "$COPY" | grep -q "TABLE DATA public users"; then
  echo "BACKUP IS HOME AND READABLE: $COPY"
else
  echo "The copy is here, but I could not read it. Is Docker open?"
  exit 1
fi
# the privacy page promises 7 days, so older copies go away here too
find "$FOLDER" -name "*.dump" -mtime +7 -delete
