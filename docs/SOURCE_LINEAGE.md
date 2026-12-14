# Source lineage and reuse policy

Baseline 653b0bc26aee57aa84f2e5773a73efc6188ae6c7 in 3scud3r0/Nabla
was a clean checkout. The selected Nabla1 repository is a separate
README-only project. No source repository was modified. Discovery used
authenticated repository metadata and public Git trees. This report covers
public data only. Restricted source, paths and identifiers stay outside this
repository. Never add private archives to a public checkout.

## Archive

* [Repositories](../provenance/repositories.json) pins 36 public Git trees
  with ref snapshots, release IDs and deletion commits.
  [Manifest](../provenance/source_manifest.jsonl) is searchable by repo/path,
  Git object and SHA-256. 27,975 entries map to 15,807 distinct Git objects.
  Symlink hashes cover the link text. The SandboxScience gitlink in Nova
  records a commit, with no vendored content. Resolve the SHA through the
  corresponding repository. Preservation depends on object availability.
* [Anchor checks](../provenance/integration_status.json) compare literal
  paths, prefixes and wildcard patterns against the tree. 406 matched, 44
  did not. A missing anchor can indicate a rename or a descriptive phrase.
  No claim of semantic equivalence follows from matching a filename.
* [Duplicate groups](../provenance/duplicates.json) identify 56 identical
  hashes spanning repositories for regular files of at least 128 bytes
  outside likely vendor directories. [Deletion events](../provenance/removed_objects.json)
  preserve prior object IDs from parent diffs, including renames seen as
  removal plus addition. Paths omitted for historical objects. Review
  removals before trying to recover anything sensitive.
* [License hints](../provenance/license_matrix.json) and
  [third-party review](../provenance/third_party_manifest.json) are discovery
  aids. File heuristics can miss third-party material. No grant is inferred
  from public availability. No external implementation is copied here.
  The historical snapshot disposition covers source bytes. New code under
  nablamath uses the host license. Review every candidate and its dependencies
  before importing upstream code. Particularly separate Nova's SandboxScience,
  Neuralis upstream components and Neural-Lab's third-party lock.
* [Capability lineage](../provenance/capability_lineage.json) maps host
  implementations and bounded data adapters. Indexed projects do not become
  trusted plugins. Keep alternatives outside the default runtime until their
  correctness, attribution, compatibility and scope are reviewed.

## Rebuild and verify

Prepare a local directory containing public Git repositories named like the
entries in repositories.json, with the pinned commits present. Bare clones
work. No checkout, import or execution of foreign programs is required.

```sh
python tools/genesis_inventory.py /path/to/public-git --output /tmp/audit
cmp provenance/source_manifest.jsonl /tmp/audit/source_manifest.jsonl
python tools/genesis_conformance.py /path/to/public-git
```

The conformance runner reads fixed fixtures by revision and verifies their
digests first. At the pinned revisions the last command exits 1 because the
Alem-do-Voto checksums are stale. See the [captured report](../provenance/conformance.json).
The archive can be queried with e.g. `grep '"repo":"CNGE"' provenance/source_manifest.jsonl`.

For a UTF-8 review bundle, prepare a reviewed JSON object mapping each
authorized relative path to its SHA-256. Independently check licenses,
personal data, secrets, third-party content and purpose before approving
hashes. The path filters are additional precautions. Use different reviewed
lists and separate storage for public and authorized private exports.

```sh
python tools/genesis_inventory.py /path/to/repo --revision FULL_COMMIT_SHA \
  --reviewed /path/to/reviewed.json --output /path/to/new-bundle.txt
```

The exporter reads pinned regular blobs, requires matching hashes and refuses
overwrites. The existing [canonical bundle](SOURCE_BUNDLES.md) continues to
cover the active project, including new code.
