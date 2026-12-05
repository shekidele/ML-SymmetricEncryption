import json

import pytest

from security_engine import decrypt_message, encrypt_message, generate_key


def test_aes_gcm_round_trip():
    key = generate_key()
    message = "This is a synthetic confidential example."
    envelope = encrypt_message(message, key)
    assert envelope["algorithm"] == "AES-256-GCM"
    assert decrypt_message(envelope, key) == message


def test_wrong_key_is_rejected():
    envelope = encrypt_message("private sample", generate_key())
    with pytest.raises(ValueError, match="Authentication failed"):
        decrypt_message(envelope, generate_key())


def test_modified_ciphertext_is_rejected():
    key = generate_key()
    envelope = encrypt_message("private sample", key)
    envelope["ciphertext"] = envelope["ciphertext"][:-4] + "AAAA"
    with pytest.raises(ValueError):
        decrypt_message(envelope, key)


def test_json_envelope_is_supported():
    key = generate_key()
    envelope = encrypt_message("hello", key)
    assert decrypt_message(json.dumps(envelope), key) == "hello"


def test_empty_message_is_rejected():
    with pytest.raises(ValueError, match="cannot be empty"):
        encrypt_message("", generate_key())
