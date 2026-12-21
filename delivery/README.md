# Windows downloads

Use this service only on a dedicated HTTPS origin with Cloudflare Workers, private R2 storage and D1. Static hosting and local files keep working without these services. A static site alone cannot enforce an individual agreement on a public ZIP.

## What the recipient does

1. On Downloads, choose Market or Trades, select the Windows architecture and choose **Download for Windows**.
Choose **Build from source** on either product for local build instructions. The static fallback shows **Show Windows build steps** when Windows delivery is disabled.

2. Review the exact package, conditions and notices. **Verify this installer** or **Verify this ZIP** shows the expected hash and source revision.
3. If you accept, check the box and choose **Agree and download**. Cancel returns to your selection. A new attempt requires a fresh review. Compare the file with its displayed hash before running setup or extracting a ZIP.

The Windows components included with Python carry additional terms. Limdex source remains MIT-licensed. Each download requires its own agreement. The service does not verify a visitor’s identity.

If a transfer stops, delete the partial download and open a new review. An accepted request cannot be reused. The Worker checks the deployed terms page against the release manifest before showing the form and again before sending the file. A missing or mismatched page stops delivery. Keep the Worker and assets on the same revision and disable HTML rewriting.

## Test without accounts

Run from the website checkout with Python 3.12 and Node.js 24.

```powershell
python -m unittest discover -s site
python -m unittest discover -s delivery
node --test delivery/test_worker.mjs
```

These checks use synthetic data. They need no cloud resources, signing secrets or Windows packages.

## Prepare a deployment offline

Start with an independently trusted private release review. It must contain its original `SHA256SUMS.txt`, the four ZIPs under `release-windows` and the verified `agreements/{x64,x86}/final` folders with the agreement kit, expanded notices and verification report. Keep the source revisions in [releases.json](../site/releases.json) in sync. For migrated repositories, use the public revision for commit and the exact revision in the reviewed archive for windows_commit. Remove this override for new builds from the public revision. A checksum supplied alongside an untrusted archive cannot authenticate the publisher.

Use an existing private parent directory outside all repositories and the review. Choose a new output folder. The example targets `https://limdex.app` and uses sample storage values. Use `https://downloads.example.invalid` for isolated tests. Replace the D1 ID and R2 bucket with real private resources only when preparing an approved deployment. To include the optional Chrome downloads, add `--catalog-zip PATH` and `--adurite-zip PATH` with the reviewed extension files.

```powershell
python delivery/assemble.py --review $Review --out $Output `
  --origin https://limdex.app `
  --database-id 11111111-1111-4111-9111-111111111111 --bucket sample-private
```

On Windows, add `--windows-setup` to compile four per-user setup EXEs with the .NET Framework compiler. The production site uses `index.mjs` as its entry point and includes the Catalog companion. A ZIP-only build uses the original review URL. The setup review adds `/setup` to that URL and links back to the manual ZIP. The two forms cannot be exchanged. Keep the exact built EXEs and their manifest together since a fresh compile changes the hashes.

Setup checks both WebView2 registry scopes and the matching VC v14 installation. It downloads missing components over HTTPS, checks the Authenticode signature and Microsoft publisher and invokes the vendor installers interactively. Setup never launches the desktop app without a click. Compile `windows\TestSetup.cs` as a separate console executable with the .NET Framework compiler and pass each setup path and expected app filename. The harness uses a temporary folder and simulated runtime installers. Add `--check-microsoft` to also fetch and verify Microsoft packages without running them.

The assembler validates source revisions, documents, notices, terms and package contents. It fails on inconsistent inputs. Review the fixed wording and digests in `prepare.py` when upstream terms change. Run a Wrangler 4 dry run from the generated `worker` directory with `wrangler deploy --dry-run`.

| Output | Where it belongs |
| --- | --- |
| `worker/public/` | Static pages and optional Chrome ZIPs only |
| `worker/manifest.json` | Compiled into the Worker with the agreement and release metadata |
| `worker/schema.sql` | D1 database initialization |
| `worker/wrangler.json` | Dedicated origin, bindings and daily cleanup. Delivery starts disabled |
| `objects/` | Eight private R2 objects plus four EXEs when enabled. Never serve this directory as site content |

Keep the complete output private. Do not expose the package store through a public bucket, GitHub download, public build log, CI artifact or signed redirect. Use separate access permissions for the site and private release storage.

## Activate on an approved host

1. Confirm control of the domain and working HTTPS. Review the wording and effective dates in both [policies](../site/README.md#policies-and-licenses). Confirm that `privacy@limdex.app` receives mail and sends replies without disclosing a personal address. Keep the entire preview private until publication is approved. For restricted testing, limit access to an approved network at the edge.
2. Use a fresh D1 database and a private R2 bucket. The earlier prototype’s receipt schema is incompatible. Preserve any earlier test databases separately. Disable the bucket’s public development URL and custom domains. Disable shared caching, transformations and request logging for `/windows/*`. Reserve a unique numeric rate-limit namespace for this service in the account.
3. In the generated `worker` folder, initialize the D1 binding with `wrangler d1 execute RECEIPTS --remote --file schema.sql`. Upload each object from the sibling `objects` folder under its exact filename. Prefer a client that sends a verified SHA-256 checksum. The following PowerShell loop uses Wrangler and checks filenames before transfer.

```powershell
$bucket = (Get-Content -Raw wrangler.json | ConvertFrom-Json).r2_buckets[0].bucket_name
$files = @(Get-ChildItem -LiteralPath ../objects -File)
if ($files.Count -notin 8,12) { throw 'Unexpected object count' }
foreach ($file in $files) {
    $hash = (Get-FileHash -Algorithm SHA256 -LiteralPath $file.FullName).Hash.ToLowerInvariant()
    if ($file.Name -cnotin "$hash.zip","$hash.exe") { throw 'Object hash mismatch' }
    wrangler r2 object put "$bucket/$($file.Name)" --file $file.FullName --remote
    if ($LASTEXITCODE) { throw 'Upload failed' }
}
```

4. With the preview restricted, deploy the disabled configuration using `wrangler deploy`. Set `RECEIPT_SECRET` using the hidden prompt from `wrangler secret put RECEIPT_SECRET`. Use 32 random bytes encoded as 64 lowercase hexadecimal characters. Store the secret in an approved secret manager. Never put it in a config file or shell history.
5. Verify the static fallback. Then set the generated configuration’s `ENABLED` variable to the string `"true"` and redeploy privately. Use a clean browser to verify that the terms open directly, the checkbox is empty and the attachment requires a valid submission. Inspect the response headers. Test all offered packages with individually consenting recipients. Check receipt counts, download hashes and CPU use on the chosen plan. Without a stored SHA-256, the Worker hashes the complete object and reopens that same version before delivery. Confirm the largest package fits the plan. Check an expired review, a replay and a canceled review.
6. Confirm that platform logs, backups and the privacy notice fit the intended retention policy. Verify the cleanup trigger. Broaden access only after an independent release decision. For rollback, restrict the preview first, disable delivery and redeploy. Rotate the secret to invalidate outstanding forms. Preserve the database and scheduled cleanup when rolling back the site.

## Receipts and request limits

Opening a review sets a random first-party cookie for 15 minutes. Opening another review in the same browser refreshes its lifetime. The server signs each form separately and binds it to the browser, origin, build, architecture, legal text and notices. Forms expire 15 minutes after issue. Only a same-origin submission with explicit assent can request a Windows package. An atomic D1 insert prevents replay. The receipt records permission to send that package. It cannot identify the visitor or prove that the transfer finished.

The Worker uses the Cloudflare-provided client address to derive a temporary rate-limit key. The edge counts requests by method and location, with a target of 30 per minute. The key changes hourly. Shared networks can share this limit. A rate-limited browser can retry after one minute.

Receipts contain a one-use random request ID, acceptance time, build details, package and document hashes, and the checkbox statement. The service saves no email, IP address, browser cookie or rate-limit key in D1. Preserve the release manifest and its matching public files privately to interpret the hashes. Assembly hashes the exact bytes of `public/docs-terms.html` with SHA-256. The receipt’s agreement hash covers the JSON array of Windows agreement, conditions, checkbox statement and site terms hash, in that order. Deploy the Worker and assets together and clear stale caches. A change to the terms invalidates open forms. The checkbox cannot verify age, identity or parental authority. Restrict database access. The daily job removes receipts older than 365 days. Provider logs and backup retention are managed separately.
