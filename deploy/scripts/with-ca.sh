#!/bin/sh
# Starts a FINline process that also trusts one more certificate authority: the one that signed the Vault's
# certificate (or another internal service's), which public authorities did not sign.
# Set DEPLOY_EXTRA_CA_FILE to that authority's certificate (PEM). Without it, the command starts unchanged.
# The public authorities stay trusted, so lenders, Fayda and eSignet still work.
set -eu

if [ -n "${DEPLOY_EXTRA_CA_FILE:-}" ]; then
	if [ ! -r "$DEPLOY_EXTRA_CA_FILE" ]; then
		echo "with-ca.sh: cannot read DEPLOY_EXTRA_CA_FILE=$DEPLOY_EXTRA_CA_FILE" >&2
		exit 1
	fi
	bundle="${TMPDIR:-/tmp}/finline-ca-bundle.pem"
	python -c 'import certifi, shutil, sys; shutil.copyfile(certifi.where(), sys.argv[1])' "$bundle"
	cat "$DEPLOY_EXTRA_CA_FILE" >> "$bundle"
	SSL_CERT_FILE="$bundle"   # httpx (Vault, lenders, Fayda) reads it
	export SSL_CERT_FILE
fi

exec "$@"
