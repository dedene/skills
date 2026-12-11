# frozen_string_literal: true

require "openssl"
require "base64"
require "json"

# Access tokens for third-party API clients. RS256, one-hour lifetime, `kid` header,
# verifiers accept only RS256 (alg allow-list).
module OauthSigner
  ALGORITHM = "RS256"

  module_function

  def sign(claims, key, kid)
    header = b64(JSON.generate(alg: ALGORITHM, kid: kid, typ: "JWT"))
    body = b64(JSON.generate(claims))
    "#{header}.#{body}.#{b64(key.sign("SHA256", "#{header}.#{body}"))}"
  end

  def b64(data) = Base64.urlsafe_encode64(data, padding: false)
end
