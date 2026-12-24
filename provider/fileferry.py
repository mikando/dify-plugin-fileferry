from typing import Any

from dify_plugin import ToolProvider
from dify_plugin.errors.tool import ToolProviderCredentialValidationError

from fileferry_client import FileFerryError, get_credits


class FileFerryProvider(ToolProvider):
    def _validate_credentials(self, credentials: dict[str, Any]) -> None:
        try:
            get_credits(credentials.get("upload_token"))
        except FileFerryError as exc:
            raise ToolProviderCredentialValidationError(str(exc)) from None
