# FileFerry for Dify

Turn a file from a Dify workflow into a temporary download link. Check your remaining storage and download credits before sharing a report, PDF, image or archive.

## Connect FileFerry

1. Install **FileFerry** in your Dify workspace. For a local build, use **Plugins → Install from local package** and select the `.difypkg` in an isolated development instance that accepts local packages.
2. Sign in to a [FileFerry client](https://fileferry.tinysmartapps.com/) and open **Settings → Upload token → Copy upload token**.
3. In Dify, authorize FileFerry with that upload token. Saving the connection checks the balance without creating a share. Both tools use the same connection.

You need a FileFerry account with available credits to share a file. Use the same account in a FileFerry client to manage credits and previously shared files.

## Share a report

Import [the example workflow](https://github.com/mikando/dify-plugin-fileferry/blob/main/examples/share-report.yml) in Dify Studio. Select your connection in both tools. Run the workflow with a small PDF or CSV. No language model is required.

**User Input → Get Credits → Share File → Output**

The example returns the link and the balances measured before the upload. A successful run creates a new share. Repeating it can consume additional credits.

### Get Credits

- `remaining_storage_byte_days` is the available storage budget. A 1,000-byte file kept for three days uses 3,000 byte-days.
- `remaining_bandwidth_bytes` is the remaining download traffic in bytes.

### Share File

| Input | How to use it |
| --- | --- |
| File | Map one Dify file from User Input or a previous tool. |
| File name | Optionally override the original name, including its extension. |
| Keep for days | Choose 1 to 365 whole days. The default is one day. |
| Download password | Optional recipient password. Keep it separate from the upload token and send it separately from the link. |
| Direct download | Off by default. Enable to skip the branded page. Password protection still applies. |
| Logo URL | Optional public HTTPS image URL. |

Use `download_url` in the next step. The tool also returns `file_name`, `file_size` in bytes and `keep_for_days`. The text output contains the link. Each tool includes structured JSON.

## Connectivity and limits

The plugin needs access to Dify's file service and outbound HTTPS to `gateway.ephemeral-files.appcache.net` and upload hosts under `*.ephemeral-files.appcache.net`. Dify's file limits, available memory and execution timeouts apply. The SDK loads the selected file into memory. FileFerry receives 4 MiB chunks and the tool verifies SHA-256 before publishing.

For a file read error, check that the plugin runtime can access Dify's internal file service. For a quota error, run **Get Credits**. After a timeout, check existing shares before retrying.

## Privacy and support

Share only files intended for external delivery. Anyone with an unprotected link can access the file until expiry. Keep run history and workflow exports private. See [privacy details](https://github.com/mikando/dify-plugin-fileferry/blob/main/PRIVACY.md).

[Source repository](https://github.com/mikando/dify-plugin-fileferry) · [Issues](https://github.com/mikando/dify-plugin-fileferry/issues) · contact@appcache.net · MIT
