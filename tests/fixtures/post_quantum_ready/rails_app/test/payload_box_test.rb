# frozen_string_literal: true

require "minitest/autorun"
require "payload_box"

class PayloadBoxTest < Minitest::Test
  KEY = OpenSSL::PKey::RSA.new(2048) # throwaway test key, generated per run

  def test_round_trip
    assert_equal "hello", PayloadBox.open(PayloadBox.seal("hello", KEY.public_key), KEY)
  end

  def test_tampered_blob_fails
    blob = PayloadBox.seal("hello", KEY.public_key)
    tampered = blob[0..-3] + (blob[-2] == "A" ? "B" : "A") + blob[-1]
    assert_raises(OpenSSL::Cipher::CipherError, ArgumentError) { PayloadBox.open(tampered, KEY) }
  end

  def test_unknown_format_fails_closed
    assert_raises(ArgumentError) { PayloadBox.open("v9:abc", KEY) }
  end
end
