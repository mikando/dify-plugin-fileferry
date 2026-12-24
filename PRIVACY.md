# FileFerry for Dify privacy policy

**Connection.** Dify manages the upload token as a provider credential. The plugin sends it in the X-Api-Key header only to https://gateway.ephemeral-files.appcache.net for balance checks and file reservations. Authorization also checks the balance.

**Sharing.** Dify supplies the selected file through its file service. The plugin reads the file in memory. It sends the name, byte length, lifetime, download mode and any supplied recipient password and logo URL to the FileFerry gateway. The gateway assigns a temporary key and an HTTPS upload host under *.ephemeral-files.appcache.net. The plugin sends the file in chunks to that host, compares the SHA-256 digest and requests a temporary link. It does not fetch the logo. Use a public image, since loading it can reveal the recipient’s IP address to the image host.

**Retention.** FileFerry stores the shared file for the selected lifetime (1–365 days) and manages account usage. Use a FileFerry client to manage past shares. The plugin creates no local file archive, persistent credential store, telemetry or application logs. Dify and hosting infrastructure may retain workflow inputs, configuration, execution traces and outputs under their own policies. Protect exports and run history, particularly passwords, filenames, credit balances and links.

**Access.** The output contains the temporary URL, file name, size and lifetime or the two credit balances. Neither token nor the password is returned. Anyone with the link can download an unprotected file while it remains available. Use a separate download password for restricted sharing. Do not use this integration for sensitive personal records.

Contact contact@appcache.net for privacy questions.
