from collections.abc import Generator
from typing import Any

from dify_plugin import Tool
from dify_plugin.entities.tool import ToolInvokeMessage
from dify_plugin.file.file import File

from fileferry_client import FileFerryError, share_file


class ShareFileTool(Tool):
    def _invoke(self, tool_parameters: dict[str, Any]) -> Generator[ToolInvokeMessage, None, None]:
        source = tool_parameters.get("file")
        if not isinstance(source, File):
            raise FileFerryError("Select a single Dify file.")
        try:
            data = source.blob
        except Exception:
            # Dify's file retrieval errors can contain signed URLs.
            raise FileFerryError("Dify could not read the file. Upload it again and retry.") from None
        if source.size and source.size != len(data):
            raise FileFerryError("The file size changed during transfer.")
        result = share_file(
            self.runtime.credentials.get("upload_token"),
            data,
            file_name=(tool_parameters.get("file_name") or "").strip() or source.filename,
            days=tool_parameters.get("keep_for_days", 1),
            direct=tool_parameters.get("direct_download", False),
            password=tool_parameters.get("download_password"),
            logo=tool_parameters.get("logo_url"),
        )
        yield self.create_text_message(result["download_url"])
        yield self.create_json_message(result)
        for name, value in result.items():
            yield self.create_variable_message(name, value)
