"""Core ML classification and authenticated encryption helpers.

This is an educational prototype. Do not use its small sample dataset as a
production data-loss-prevention policy.
"""
from __future__ import annotations

import base64
import json
import secrets
from pathlib import Path
from typing import Any

import pandas as pd
from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix
from sklearn.model_selection import train_test_split
from sklearn.naive_bayes import MultinomialNB
from sklearn.pipeline import Pipeline

DATA_PATH = Path(__file__).resolve().parent / "message.csv"
RANDOM_STATE = 42


def load_dataset(path: str | Path = DATA_PATH) -> pd.DataFrame:
    """Load and validate the labelled message dataset."""
    data = pd.read_csv(path)
    required = {"message", "label"}
    if not required.issubset(data.columns):
        raise ValueError("Dataset must contain 'message' and 'label' columns.")
    data = data.dropna(subset=["message", "label"]).copy()
    data["message"] = data["message"].astype(str).str.strip()
    data["label"] = pd.to_numeric(data["label"], errors="coerce")
    data = data.dropna(subset=["label"])
    data["label"] = data["label"].astype(int)
    data = data[data["label"].isin([0, 1])]
    data = data[data["message"] != ""]
    if data["label"].nunique() != 2 or data["label"].value_counts().min() < 2:
        raise ValueError("Training data needs at least two examples of each class.")
    return data


def build_model() -> Pipeline:
    """Create a leakage-safe text classification pipeline."""
    return Pipeline([
        ("tfidf", TfidfVectorizer(ngram_range=(1, 2), strip_accents="unicode")),
        ("classifier", MultinomialNB(alpha=0.5)),
    ])


def train_and_evaluate(path: str | Path = DATA_PATH) -> tuple[Pipeline, dict[str, Any]]:
    """Split raw text first, then fit vectorizer and classifier on training text only."""
    data = load_dataset(path)
    x_train, x_test, y_train, y_test = train_test_split(
        data["message"],
        data["label"],
        test_size=0.2,
        random_state=RANDOM_STATE,
        stratify=data["label"],
    )
    model = build_model()
    model.fit(x_train, y_train)
    predictions = model.predict(x_test)
    metrics = {
        "accuracy": float(accuracy_score(y_test, predictions)),
        "report": classification_report(
            y_test, predictions, labels=[0, 1],
            target_names=["Non-sensitive", "Sensitive"],
            output_dict=True, zero_division=0,
        ),
        "confusion_matrix": confusion_matrix(y_test, predictions, labels=[0, 1]).tolist(),
        "train_size": int(len(x_train)),
        "test_size": int(len(x_test)),
        "dataset_size": int(len(data)),
    }
    return model, metrics


def classify_message(model: Pipeline, message: str) -> dict[str, Any]:
    """Return a binary prediction and its estimated model probability."""
    if not isinstance(message, str) or not message.strip():
        raise ValueError("Enter a message before classification.")
    probabilities = model.predict_proba([message])[0]
    predicted_index = int(probabilities.argmax())
    label = int(model.classes_[predicted_index])
    return {
        "label": label,
        "category": "Sensitive" if label == 1 else "Non-sensitive",
        "confidence": float(probabilities[predicted_index]),
        "probabilities": {
            str(int(class_id)): float(probability)
            for class_id, probability in zip(model.classes_, probabilities)
        },
    }


def generate_key() -> str:
    """Generate a fresh 256-bit AES key, encoded for safe text transport."""
    return base64.urlsafe_b64encode(AESGCM.generate_key(bit_length=256)).decode("ascii")


def encrypt_message(message: str, encoded_key: str) -> dict[str, Any]:
    """Encrypt UTF-8 text with AES-256-GCM and return a portable JSON envelope."""
    if not isinstance(message, str) or not message:
        raise ValueError("Message cannot be empty.")
    try:
        key = base64.urlsafe_b64decode(encoded_key.encode("ascii"))
        if len(key) != 32:
            raise ValueError
    except Exception as exc:
        raise ValueError("The encryption key is not a valid 256-bit key.") from exc

    nonce = secrets.token_bytes(12)
    ciphertext = AESGCM(key).encrypt(nonce, message.encode("utf-8"), None)
    return {
        "version": 1,
        "algorithm": "AES-256-GCM",
        "nonce": base64.b64encode(nonce).decode("ascii"),
        "ciphertext": base64.b64encode(ciphertext).decode("ascii"),
    }


def decrypt_message(envelope: dict[str, Any] | str, encoded_key: str) -> str:
    """Authenticate and decrypt an AES-GCM envelope."""
    try:
        payload = json.loads(envelope) if isinstance(envelope, str) else envelope
        if payload.get("version") != 1 or payload.get("algorithm") != "AES-256-GCM":
            raise ValueError("Unsupported encrypted-message format.")
        key = base64.urlsafe_b64decode(encoded_key.encode("ascii"))
        if len(key) != 32:
            raise ValueError
        nonce = base64.b64decode(payload["nonce"], validate=True)
        ciphertext = base64.b64decode(payload["ciphertext"], validate=True)
        if len(nonce) != 12:
            raise ValueError
        plaintext = AESGCM(key).decrypt(nonce, ciphertext, None)
        return plaintext.decode("utf-8")
    except InvalidTag as exc:
        raise ValueError("Authentication failed: the key is incorrect or the message was modified.") from exc
    except (KeyError, TypeError, UnicodeError, json.JSONDecodeError, ValueError) as exc:
        if isinstance(exc, ValueError) and str(exc).startswith(("Unsupported", "Authentication")):
            raise
        raise ValueError("Invalid encrypted message or key.") from exc
