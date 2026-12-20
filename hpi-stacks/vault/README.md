# Vault

Vaultwarden secret storage.

## Vaultwarden items

None are mapped specifically for the Vaultwarden stack itself. Its master
password is stored as the `hpi_vault_token` Docker secret for the loader, not
as an item inside the vault. See the
[shared prerequisites](../../../homepi-stacks/README.md#shared-secret-prerequisites).
