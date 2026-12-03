#!/usr/bin/env bash
# Add (or update) a family member who is allowed to text the assistant.
#   ./scripts/add_member.sh "+15551234567" "Mom"
#   ./scripts/add_member.sh "+15551234567" "Mom" "mom@example.com"
# Phone numbers must be in +1XXXXXXXXXX format.
# STACK: can be changed.
set -euo pipefail

PHONE="${1:?phone number, like +15551234567}"
NAME="${2:?name, like Mom}"
EMAIL="${3:-}"
TABLE="${STACK:-family-assistant}-family-members"

ITEM="{\"phone\": {\"S\": \"$PHONE\"}, \"name\": {\"S\": \"$NAME\"}"
if [ -n "$EMAIL" ]; then
  ITEM="$ITEM, \"email\": {\"S\": \"$EMAIL\"}"
fi
ITEM="$ITEM}"

aws dynamodb put-item --table-name "$TABLE" --item "$ITEM"
echo "Added $NAME ($PHONE) to $TABLE"
