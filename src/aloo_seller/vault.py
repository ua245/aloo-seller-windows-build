class CredentialVault:
    """Store profile credentials in the OS keyring, never in SQLite."""

    SERVICE = "Aloo Seller"
    FIELDS = {"lwa_client_id", "lwa_client_secret", "lwa_refresh_token", "seller_id", "tavily_api_key", "ads_client_id", "ads_client_secret", "ads_refresh_token"}

    def __init__(self, backend=None):
        if backend is None:
            import keyring
            backend = keyring
        self._backend = backend

    def _name(self, profile_id: str, field: str) -> str:
        if profile_id not in ("uk", "us") or field not in self.FIELDS:
            raise ValueError("unsupported credential scope")
        return f"{profile_id}:{field}"

    def set(self, profile_id: str, field: str, value: str) -> None:
        if not value:
            raise ValueError("credential value is empty")
        self._backend.set_password(self.SERVICE, self._name(profile_id, field), value)

    def get(self, profile_id: str, field: str) -> str | None:
        return self._backend.get_password(self.SERVICE, self._name(profile_id, field))

    def __repr__(self) -> str:
        return "CredentialVault(service='Aloo Seller')"
