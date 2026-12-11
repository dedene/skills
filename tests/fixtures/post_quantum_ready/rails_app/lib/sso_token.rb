# frozen_string_literal: true

require "openssl"
require "base64"
require "json"

# Short-lived SSO handoff tokens between our own services (HS256, shared secret from ENV).
module SsoToken
  module_function

  def issue(claims, secret = ENV.fetch("SSO_SECRET"))
    header = b64(JSON.generate(alg: "HS256", typ: "JWT"))
    body = b64(JSON.generate(claims))
    "#{header}.#{body}.#{b64(OpenSSL::HMAC.digest("SHA256", secret, "#{header}.#{body}"))}"
  end

  def b64(data) = Base64.urlsafe_encode64(data, padding: false)
end
