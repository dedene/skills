# frozen_string_literal: true

require "openssl"
require "base64"

# Encrypts customer documents, which are retained for 10 years.
# Format v1: AES-256-GCM data key wrapped with RSA-OAEP to the app's own key pair.
# The same app encrypts and decrypts; nobody else holds the private key.
module PayloadBox
  module_function

  def seal(plaintext, public_key)
    cipher = OpenSSL::Cipher.new("aes-256-gcm").encrypt
    key = cipher.random_key
    iv = cipher.random_iv
    cipher.auth_data = "v1"
    ciphertext = cipher.update(plaintext) + cipher.final
    wrapped = public_key.encrypt(key, rsa_padding_mode: "oaep")
    "v1:" + [wrapped, iv, cipher.auth_tag, ciphertext].map { |part| Base64.strict_encode64(part) }.join(".")
  end

  def open(blob, private_key)
    version, rest = blob.split(":", 2)
    raise ArgumentError, "unknown payload format #{version.inspect}" unless version == "v1"

    wrapped, iv, tag, ciphertext = rest.split(".").map { |part| Base64.strict_decode64(part) }
    key = private_key.decrypt(wrapped, rsa_padding_mode: "oaep")
    decipher = OpenSSL::Cipher.new("aes-256-gcm").decrypt
    decipher.key = key
    decipher.iv = iv
    decipher.auth_tag = tag
    decipher.auth_data = "v1"
    decipher.update(ciphertext) + decipher.final
  end
end
