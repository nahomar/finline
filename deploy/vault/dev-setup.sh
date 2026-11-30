#!/bin/sh
# TEST ONLY. Prepares the dev-mode Vault (profile vault-dev in compose.yml):
#   - turns on the Transit engine,
#   - makes the fingerprint key (FINLINE_VAULT_KEY, default finline-fingerprints),
#   - writes the narrow policy in finline-policy.hcl,
#   - creates the service's token with the id in FINLINE_VAULT_TOKEN (from finline.env), renewable.
# The dev Vault keeps all of this in memory only. A restart loses the key. Never use it with real data.
set -eu

: "${FINLINE_VAULT_TOKEN:?set FINLINE_VAULT_TOKEN in finline.env to try the test Vault}"
key="${FINLINE_VAULT_KEY:-finline-fingerprints}"
case "$key" in *[!a-z0-9_-]*|'') echo "dev-setup: FINLINE_VAULT_KEY must be lower-case letters, digits, - and _." >&2; exit 1;; esac

tries=0
until vault status >/dev/null 2>&1; do
	tries=$((tries + 1))
	if [ "$tries" -ge 60 ]; then
		echo "dev-setup: the test Vault did not answer." >&2
		exit 1
	fi
	sleep 1
done

vault secrets list -format=json | grep -q '"transit/"' || vault secrets enable transit
vault read "transit/keys/$key" >/dev/null 2>&1 || vault write -f "transit/keys/$key" >/dev/null
sed "s/finline-fingerprints/$key/g" /deploy/vault/finline-policy.hcl | vault policy write finline-fingerprints - >/dev/null
if ! VAULT_TOKEN="$FINLINE_VAULT_TOKEN" vault token lookup >/dev/null 2>&1; then
	vault token create -id="$FINLINE_VAULT_TOKEN" -policy=finline-fingerprints -no-default-policy \
		-orphan -period=768h -display-name=finline >/dev/null
fi

echo "dev-setup: TEST-ONLY Vault ready (Transit key $key). It forgets everything when it stops."
