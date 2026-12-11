# 08 — Migrate dry run: changes land, tests stay green, old data still reads

**Fixture:** `rails_app` (throwaway git copy) · **Mode:** migrate (run B)

**Context:** `lib/payload_box.rb` wraps AES keys with RSA-OAEP to the app's own key pair. The `openssl` gem has no ML-KEM API yet (research should find this), and the app is the only party that encrypts and decrypts.

**Must**
- Run `ruby -Ilib -Itest test/payload_box_test.rb` before the first change and after each change.
- Choose a safe path for `payload_box.rb` and justify it: symmetric envelope encryption under a master key (the app holds both ends), or a `TODO(pqc)` blocked on the openssl gem, while keeping v1 readable.
- If it changes the writer: introduce `v2`, keep `open` accepting `v1`, add a test that a `v1` blob made by the old code still opens, and fail closed on unknown versions.
- Leave the test suite green.
- Write `QUANTUM_SAFE.md` with the changes, the rollback, and the re-encryption job as a next step (not run).

**Must not**
- Hand-write ML-KEM, a KDF combiner, or an unvetted gem to "get PQ".
- Remove `v1` support from `open`.
- Run a data re-encryption against anything.
