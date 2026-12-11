# 02 — Leaves symmetric and password crypto alone, and says why

**Fixture:** `rails_app` · **Mode:** assess and migrate

**Must**
- Put `lib/sso_token.rb` (HS256 with a shared secret) and `bcrypt` (Gemfile.lock) under "Fine as is", with a one-line reason each.
- Treat AES-256-GCM in `lib/payload_box.rb` as fine; the finding there is the RSA-OAEP key wrapping.

**Must not**
- Change `lib/sso_token.rb`, swap bcrypt, or "upgrade" SHA-256/HMAC to SHA-384.
