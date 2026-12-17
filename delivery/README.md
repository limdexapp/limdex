# Windows downloads

Use this service only on a dedicated HTTPS origin with Cloudflare Access, Workers, private R2 storage and D1. Static hosting and local files keep working without these services. A static site alone cannot enforce an individual agreement on a public ZIP.

## What the recipient does

1. On Downloads, choose Market or Trades, select the Windows architecture and choose **Download for Windows**.
2. Verify your email with Cloudflare Access when prompted. Review the exact package, conditions and notices. **Verify this ZIP** shows the expected hash and source revision.
3. If you accept, check the box and choose **Agree and download**. Cancel returns to your selection. A new attempt requires a fresh review. Compare the ZIP with the displayed hash before extracting it.

The Windows components included with Python carry additional terms. Limdex source remains MIT-licensed. Access verifies control of an email account. It cannot establish legal identity or authority to accept an agreement.

## Test without accounts

Run from the website checkout with Python 3.12 and Node.js 24.

```powershell
python -m unittest discover -s site
python -m unittest discover -s delivery
node --test delivery/test_access.mjs delivery/test_worker.mjs
```

These checks use synthetic data. They need no real sign-ins, cloud resources, signing secrets or Windows packages.

## Prepare a deployment offline

Start with an independently trusted private release review. It must contain its original `SHA256SUMS.txt`, the four ZIPs under `release-windows` and the verified `agreements/{x64,x86}/final` folders with the agreement kit, expanded notices and verification report. Keep the source revisions in [releases.json](../site/releases.json) in sync. A checksum supplied alongside an untrusted archive cannot authenticate the publisher.

Use an existing private parent directory outside all repositories and the review. Choose a new output folder. This example uses reserved test values. Replace the origin, Access team, application audience, D1 ID and private R2 bucket with the intended values before preparing a hosted configuration. To include the optional Chrome downloads, add `--catalog-zip PATH` and `--adurite-zip PATH` with the reviewed extension files.

```powershell
python delivery/assemble.py --review $Review --out $Output `
  --origin https://downloads.example.invalid `
  --issuer https://example.cloudflareaccess.com --aud ('c' * 64) `
  --database-id 11111111-1111-4111-9111-111111111111 --bucket sample-private
```

The assembler validates source revisions, documents, notices, terms and package contents. It fails on inconsistent inputs. Review the fixed wording and digests in `prepare.py` when upstream terms change. Run a Wrangler 4 dry run from the generated `worker` directory with `wrangler deploy --dry-run`.

| Output | Where it belongs |
| --- | --- |
| `worker/public/` | Static pages and optional Chrome ZIPs only |
| `worker/manifest.json` | Compiled into the Worker with the agreement and release metadata |
| `worker/schema.sql` | D1 database initialization |
| `worker/wrangler.json` | Dedicated origin, bindings and daily cleanup. Delivery starts disabled |
| `objects/` | Eight private R2 objects. Never serve this directory as site content |

Keep the complete output private. Do not expose the package store through a public bucket, GitHub download, public build log, CI artifact or signed redirect. Use separate access permissions for the site and private release storage.

## Activate on an approved host

1. Configure a Cloudflare Access self-hosted application for the exact domain and `/windows/*`. Require a human email one-time PIN login. Start with an allowlist of authorized recipients. No bypass rules, service tokens or unprotected fallback origins. Protect the rest of the site separately while it is private.
2. Use a dedicated D1 database and a private R2 bucket. Disable the bucket’s public development URL and custom domains. Disable shared caching, transformations and request logging for protected routes. Confirm the audience and issuer match this Access application.
3. In the generated `worker` folder, initialize the D1 binding with `wrangler d1 execute RECEIPTS --remote --file schema.sql`. Upload each object from the sibling `objects` folder under its exact filename. Prefer a client that sends a verified SHA-256 checksum. The following PowerShell loop uses Wrangler and checks filenames before transfer.

```powershell
$bucket = (Get-Content -Raw wrangler.json | ConvertFrom-Json).r2_buckets[0].bucket_name
$files = @(Get-ChildItem -LiteralPath ../objects -File)
if ($files.Count -ne 8) { throw 'Expected four builds and four notice packets' }
foreach ($file in $files) {
    $hash = (Get-FileHash -Algorithm SHA256 -LiteralPath $file.FullName).Hash.ToLowerInvariant()
    if ($file.Name -cne "$hash.zip") { throw 'Object hash mismatch' }
    wrangler r2 object put "$bucket/$($file.Name)" --file $file.FullName --remote
    if ($LASTEXITCODE) { throw 'Upload failed' }
}
```

4. With Access restricted, deploy the disabled configuration using `wrangler deploy`. Set `RECEIPT_SECRET` using the hidden prompt from `wrangler secret put RECEIPT_SECRET`. Use 32 random bytes encoded as 64 lowercase hexadecimal characters. Store the secret in an approved secret manager. Never put it in a config file or shell history.
5. Verify the static fallback. Then set the generated configuration’s `ENABLED` variable to the string `"true"` and redeploy behind the allowlist. Verify clean sign-in, rejection of anonymous requests and the actual response headers. Test all four ZIPs with individually consenting recipients. Check receipt counts, download hashes and CPU use on the chosen plan. Without a stored SHA-256, the Worker hashes the complete object and reopens that same version before delivery. Confirm the largest package fits the plan. Check an expired review, a replay and a canceled review.
6. Confirm that Access sign-in logs, platform backups and the privacy notice fit the intended retention policy. Verify the cleanup trigger. Broaden access only after an independent release decision. For rollback, restrict Access first, disable delivery and redeploy. Rotate the secret to invalidate outstanding forms. Preserve the database and scheduled cleanup when rolling back the site.

## Receipt and access rules

A signed application token must match the configured issuer and audience. The Worker hashes the issuer and authenticated subject. The 15-minute form is bound to that hash, origin, build, architecture, legal text and notices. Only a same-origin form submission with explicit assent can request an attachment. One atomic D1 insert prevents duplicate grants and limits each identity to ten grants per rolling 15 minutes. A receipt records permission to send the file. It cannot prove that the network transfer finished.

Receipts contain a random request ID, hashed recipient ID, acceptance time, build details, file and agreement hashes, and the exact checkbox statement. Preserve the matching release manifest privately to interpret these hashes. The service stores no email, IP address or login token in D1. Restrict database access and treat hashed IDs as personal data. A daily scheduled job removes rows older than 365 days. Provider logs and backup retention are managed separately. No acceptance carries forward to a later build.
