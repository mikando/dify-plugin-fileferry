from collections.abc import Generator
from typing import Any

from dify_plugin import Tool
from dify_plugin.entities.tool import ToolInvokeMessage

from fileferry_client import get_credits


class GetCreditsTool(Tool):
    def _invoke(self, tool_parameters: dict[str, Any]) -> Generator[ToolInvokeMessage, None, None]:
        balances = get_credits(self.runtime.credentials.get("upload_token"))
        yield self.create_json_message(balances)
        for name, value in balances.items():
            yield self.create_variable_message(name, value)
