# The only things the FINline service may do in Vault: make keyed hashes (HMAC) with its fingerprint key,
# and keep its own token alive. It cannot read, export, rotate or delete the key.
# Used by the test Vault (dev-setup.sh) and, unchanged, by the real one (docs/RUNBOOK.md).
# If FINLINE_VAULT_KEY is not finline-fingerprints, change the two paths below to match.

path "transit/hmac/finline-fingerprints" {
  capabilities = ["update"]
}

path "transit/hmac/finline-fingerprints/*" {
  capabilities = ["update"]
}

path "auth/token/renew-self" {
  capabilities = ["update"]
}

path "auth/token/lookup-self" {
  capabilities = ["read"]
}
