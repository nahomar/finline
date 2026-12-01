#!/bin/zsh
# Run FINline against FaydaVerse's public test area (esignet.ida.fayda.et), with a published test client.
#
# 1. Open https://partner.fayda.et/docs, "Sandbox Testing Credentials", Test Client 1 (Port 3000), and copy its
#    .env block into  ~/ethioshare/finline/.fayda-test.env  (that file is never committed).
# 2. Run:  tools/fayda-test-area/run.sh  [settings file]   (other test clients: save each block to its own file,
#    for example .fayda-test-2.env, and pass it; the port comes from its REDIRECT_URI)
# 3. Open http://localhost:3000/app, choose "Sign in with Fayda", and on Fayda's page type a test FAN and the
#    test code from the same docs page. You type them; FINline never does.
#
# The test area's ID tokens name the issuer https://esignet.ida.fayda.et/v1/esignet, while its discovery document says
# https://esignet.ida.fayda.et (seen 30 November 2026). FINline checks the issuer exactly, so it is set here.
#
# Fayda's test people are shown as FINline's made-up demo people (FINLINE_ESIGNET_TEST_PEOPLE), so the lender
# console has a record to show. Every lender and loan in the demo is made up.
cd "$(dirname "$0")/../.." || exit 1
ENV_FILE=${1:-.fayda-test.env}
[ -f "$ENV_FILE" ] || { echo "Copy Test Client 1's .env block from partner.fayda.et/docs into $ENV_FILE first."; exit 1; }
val() { grep -E "^[[:space:]]*$1[[:space:]]*=" "$ENV_FILE" | head -1 | sed -E "s/^[^=]*=[[:space:]]*//; s/^[\"']//; s/[\"'][[:space:]]*$//; s/[[:space:]]+$//"; }
CLIENT_ID=$(val CLIENT_ID); REDIRECT=$(val REDIRECT_URI); KEY=$(val PRIVATE_KEY)
[ -n "$CLIENT_ID" ] && [ -n "$KEY" ] && [ -n "$REDIRECT" ] || { echo "CLIENT_ID, REDIRECT_URI or PRIVATE_KEY missing in $ENV_FILE"; exit 1; }
case "$REDIRECT" in http://localhost:300[0-9]/callback) ;; *) echo "This runner expects a published test client (http://localhost:3000/callback to :3009)."; exit 1;; esac
PORT=${REDIRECT#http://localhost:}; PORT=${PORT%%/*}
umask 077; KEYFILE=$(mktemp -t finline-fayda-key); print -r -- "$KEY" > "$KEYFILE"; trap 'rm -f "$KEYFILE"' EXIT
export FINLINE_DEMO=1 FINLINE_ESIGNET_URL=https://esignet.ida.fayda.et FINLINE_ESIGNET_CLIENT_ID="$CLIENT_ID" \
       FINLINE_ESIGNET_PRIVATE_KEY="$KEYFILE" FINLINE_ESIGNET_REDIRECT_URI="$REDIRECT" \
       FINLINE_ESIGNET_ACR=mosip:idp:acr:generated-code FINLINE_ESIGNET_UI_LOCALES=en \
       FINLINE_ESIGNET_ISSUER=${FINLINE_ESIGNET_ISSUER:-https://esignet.ida.fayda.et/v1/esignet} \
       FINLINE_ESIGNET_TEST_PEOPLE=${FINLINE_ESIGNET_TEST_PEOPLE:-3078213602903794:100000000002,6250724964867341:100000000001,8514258298164720:100000000003,5362816947854680:100000000004}
echo "FINline on http://localhost:$PORT , connected to Fayda's test area. Stop with Ctrl-C."
.venv/bin/uvicorn finline.api:app --host localhost --port $PORT --log-level info
