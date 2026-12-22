# kstuff14 artifact records

Both variants are experimental. These records describe published artifacts; they do not certify runtime reliability.

| Variant | Record | Status |
| --- | --- | --- |
| Original | [BUILD_INFO.txt](BUILD_INFO.txt) | Physical-console validation not verified |
| Experimental diagnostics | [hardened/BUILD_INFO.txt](hardened/BUILD_INFO.txt) | Physical-console validation not verified |

Each record has a distinct variant ID based on the committed binary's Git blob. The historical `hardened` directory name is retained for existing references; it is not a claim of proven stability.

## Verification limits

- Matching values in BUILD_INFO.txt and a checksum file establish metadata agreement only.
- A Git blob SHA-1 identifies repository content and is different from a file's SHA-256.
- A publication commit timestamp is not a build timestamp.
- Identifying the current patch script does not independently establish the provenance of an existing binary.
- Successful compilation, artifact integrity, reproducibility, and physical-console validation are separate claims.
- No independent binary hashing, rebuild, or hardware test was performed for this documentation update.

## Future release metadata

Record the actual build time in UTC, originating workflow run URL, source commit, patch content hash, SDK digest, compiler version, dependency revisions, build settings, artifact size, and SHA-256 together when publishing. Include the tested console model and firmware only when backed by an actual test record. Preserve unknown values explicitly rather than inferring them.

Use the variant ID when reporting an issue; the shared filename and file size do not distinguish these two artifacts.
