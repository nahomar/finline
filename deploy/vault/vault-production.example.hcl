# EXAMPLE ONLY: a starting point for the real Vault (or its open fork OpenBao), one node per site.
# compose.yml does not use this file. The steps are in docs/RUNBOOK.md, "Move the fingerprint key to Vault".
#
# What the real Vault must have, unlike the test one:
#   - its own servers in Ethiopia (Proclamation 1321/2024, Art. 22(1)), not on the FINline servers;
#   - storage on disk (Raft), so the key survives a restart;
#   - a certificate from an authority the FINline servers trust (DEPLOY_EXTRA_CA_FILE in site.env);
#   - unseal keys split between at least three people (Shamir), or an HSM; never on the Vault servers;
#   - an audit device turned on, with the default hashing of request values (never log_raw), so the
#     audit log holds no Fayda numbers;
#   - a Raft snapshot after every change to the key, kept encrypted at both sites. Without the key, no record
#     made under it can ever be found again.

ui            = false
disable_mlock = false
cluster_name  = "finline"
api_addr      = "https://vault-a.finline.internal:8200"   # placeholder name
cluster_addr  = "https://vault-a.finline.internal:8201"   # placeholder name

storage "raft" {
  path    = "/vault/data"
  node_id = "vault-a"
}

listener "tcp" {
  address         = "0.0.0.0:8200"
  cluster_address = "0.0.0.0:8201"
  tls_cert_file   = "/vault/tls/vault.crt"
  tls_key_file    = "/vault/tls/vault.key"
  tls_min_version = "tls12"
}
