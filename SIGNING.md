# Optional catalog signing

The current public catalog remains unsigned until its owner signs it. Never generate or store the publisher private key in GitHub Actions, the repository, the generated site, or a chat. Keep a protected offline backup. Use OpenSSL 3.x on a trusted publisher machine.

## First key (one-time)

Create a private directory outside the checkout and an encrypted P-256 PEM key. Example PowerShell, with OpenSSL available on PATH:

    $key = Join-Path $HOME "libraryreader-catalog-private.pem"
    if (Test-Path $key) { throw "Key already exists; do not overwrite" }
    openssl genpkey -algorithm EC -pkeyopt ec_paramgen_curve:P-256 -aes-256-cbc -out $key

Protect the file with local filesystem permissions. Choose a strong passphrase and keep it separate from the repository. Do not share the private key or its passphrase.

## Sign a catalog change

Update release histories, packages and source.json as usual. Increment sequence and generatedAt for any change to index bytes; first enabling signing should also increment sequence. Install the Python requirements and run:

    python scripts/catalog_signing.py $key

The script builds the exact deterministic index, signs it using the offline key, verifies it, writes publisher-key.txt and catalog-signature.txt (public base64 values only), then performs a normal signed build. Commit these two files together with the corresponding catalog changes. CI rebuilds and verifies the exact bytes; mismatched, missing or stale signature material fails deployment. If both signing files are absent, the publisher remains unsigned; existing pinned clients will refuse it. Do not remove both as an update workaround.

The generated website offers the public key and its SHA-256 fingerprint. Independently communicate that fingerprint via an authenticated publisher channel. Users must already explicitly trust the exact repository URL and separately review/pin the key in LibraryReader. The same site supplying the key and fingerprint is not independent identity verification.

## Rotation and recovery

Use a new protected key and run the same script with --rotate-key only when intentionally rotating. Advance catalog sequence, announce the new fingerprint through an independent authenticated channel, and have each user explicitly review and replace the pinned key. There is no automatic key rotation, no silent unsigned downgrade, and no key embedded in LibraryReader. If the key is compromised, remove trust until the publisher announces a new independently verified key. Removing and readding trust resets the device-local catalog security history. Lost keys require explicit reapproval; they cannot be reconstructed.

CI needs only OpenSSL and the existing Python dependencies. Test keys are ephemeral in temporary directories. Signatures cover exact index.json bytes, not the signature file or the web UI. Old clients may continue treating the catalog as unsigned.

The publication CI now rejects removal of signing material after a signed baseline and requires a sequence increase for key rotation. Official activation still requires the owner to generate/sign offline and commit only the public key and signature. No private key or secret is required by CI. Protect main with required checks and disallow force pushes.
