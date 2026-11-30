from aloo_seller.vault import CredentialVault


class FakeKeyring:
    def __init__(self):
        self.values = {}

    def set_password(self, service, username, value):
        self.values[(service, username)] = value

    def get_password(self, service, username):
        return self.values.get((service, username))


def test_vault_scopes_credentials_by_marketplace():
    backend = FakeKeyring()
    vault = CredentialVault(backend)
    vault.set("uk", "lwa_client_secret", "uk-secret")
    vault.set("us", "lwa_client_secret", "us-secret")
    assert vault.get("uk", "lwa_client_secret") == "uk-secret"
    assert vault.get("us", "lwa_client_secret") == "us-secret"
    assert "uk-secret" not in repr(vault)
