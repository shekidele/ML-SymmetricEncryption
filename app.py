"""Streamlit interface for the ML-assisted message protection demo."""
from __future__ import annotations

import json

import pandas as pd
import streamlit as st

from security_engine import (
    classify_message,
    decrypt_message,
    encrypt_message,
    generate_key,
    load_dataset,
    train_and_evaluate,
)

st.set_page_config(
    page_title="CipherGuard | ML Message Protection",
    page_icon="🔐",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown("""
<style>
    .main {background: #f6f8fc;}
    .block-container {padding-top: 2rem; max-width: 1180px;}
    .hero {padding: 1.5rem 1.8rem; border-radius: 18px;
           background: linear-gradient(120deg,#101c3b,#174a73); color: white;
           margin-bottom: 1.2rem;}
    .hero h1 {color: white; margin: 0;}
    .hero p {color: #dce8f5; margin-bottom: 0;}
    div[data-testid="stMetric"] {background: white; padding: 14px;
        border: 1px solid #e5eaf2; border-radius: 12px;}
</style>
""", unsafe_allow_html=True)

@st.cache_resource
def get_model():
    return train_and_evaluate()

try:
    model, metrics = get_model()
    dataset = load_dataset()
except Exception as error:
    st.error(f"Could not prepare the model: {error}")
    st.stop()

with st.sidebar:
    st.title("🔐 CipherGuard")
    st.caption("Machine-learning-assisted message protection")
    page = st.radio("Workspace", ["Protect a message", "Decrypt a message", "Model insights"])
    st.divider()
    st.caption("Prototype status")
    st.success("Model loaded")
    st.caption("Encryption: AES-256-GCM")
    st.caption("Classifier: TF-IDF + Naive Bayes")

st.markdown("""
<div class="hero">
  <h1>CipherGuard</h1>
  <p>Classify messages, protect sensitive information, and verify encrypted data.</p>
</div>
""", unsafe_allow_html=True)

st.warning(
    "Educational demonstration only. The classifier uses a small sample dataset and can make mistakes. "
    "Do not enter real passwords, payment details, identity numbers, medical records, or other confidential data."
)

if page == "Protect a message":
    st.subheader("Message protection")
    st.write("Enter sample text. The model estimates whether it contains sensitive information.")
    message = st.text_area("Message to analyse", height=150,
                           placeholder="Example: Please confirm your account password...")
    left, right = st.columns([1, 1])
    with left:
        encrypt_even_if_not_flagged = st.checkbox(
            "Encrypt this message even if the model says it is non-sensitive",
            value=False,
        )
    with right:
        st.caption("Sensitive = encrypted | Non-sensitive = shown as ordinary text")
    if st.button("Analyse and protect", type="primary", use_container_width=True):
        if not message.strip():
            st.error("Please enter a message first.")
        else:
            result = classify_message(model, message)
            st.session_state["last_prediction"] = result
            st.session_state["last_message"] = message
            st.session_state.pop("last_envelope", None)
            st.session_state.pop("last_key", None)
            st.subheader("Classification result")
            c1, c2 = st.columns(2)
            c1.metric("Predicted category", result["category"])
            c2.metric("Model confidence", f"{result['confidence']:.1%}")
            st.progress(result["confidence"])
            if result["label"] == 1 or encrypt_even_if_not_flagged:
                key = generate_key()
                envelope = encrypt_message(message, key)
                st.session_state["last_envelope"] = envelope
                st.session_state["last_key"] = key
                st.success("The message has been encrypted with authenticated AES-256-GCM.")
            else:
                st.info("The model did not flag this message. It has not been encrypted.")
                st.code(message)

    if st.session_state.get("last_envelope"):
        st.subheader("Encrypted output")
        st.caption("Store the key separately from the encrypted message. Anyone with both can decrypt it.")
        st.text_area("Encryption key — save it securely", value=st.session_state["last_key"], height=80)
        st.text_area("Encrypted message envelope (JSON)", value=json.dumps(
            st.session_state["last_envelope"], indent=2), height=160)
        st.download_button(
            "Download encrypted message",
            data=json.dumps(st.session_state["last_envelope"], indent=2),
            file_name="cipherguard_message.json",
            mime="application/json",
        )
        st.download_button(
            "Download encryption key (keep separate)",
            data=st.session_state["last_key"],
            file_name="cipherguard_key.txt",
            mime="text/plain",
        )

elif page == "Decrypt a message":
    st.subheader("Authenticated decryption")
    st.write("Paste the JSON envelope and the matching key. A wrong key or modified message will fail authentication.")
    envelope_text = st.text_area("Encrypted message JSON", height=180,
                                 placeholder='{"version": 1, "algorithm": "AES-256-GCM", ...}')
    key_text = st.text_input("AES-256 key", type="password")
    if st.button("Decrypt and verify", type="primary"):
        try:
            plaintext = decrypt_message(envelope_text, key_text)
            st.success("Authentication successful. Message decrypted.")
            st.text_area("Decrypted message", value=plaintext, height=140)
        except ValueError as error:
            st.error(str(error))

else:
    st.subheader("Model performance and dataset")
    st.write("The text vectorizer is fitted only on the training split to avoid test-data leakage.")
    a, b, c = st.columns(3)
    a.metric("Dataset messages", metrics["dataset_size"])
    b.metric("Training examples", metrics["train_size"])
    c.metric("Test examples", metrics["test_size"])
    st.metric("Hold-out accuracy", f"{metrics['accuracy']:.1%}")
    report = metrics["report"]
    report_rows = []
    for name in ("Non-sensitive", "Sensitive"):
        row = report[name]
        report_rows.append({
            "Class": name,
            "Precision": row["precision"],
            "Recall": row["recall"],
            "F1-score": row["f1-score"],
            "Support": int(row["support"]),
        })
    st.dataframe(pd.DataFrame(report_rows).set_index("Class"), use_container_width=True)
    st.caption("Confusion matrix: rows are actual classes; columns are predicted classes.")
    st.dataframe(
        pd.DataFrame(metrics["confusion_matrix"],
                     index=["Actual non-sensitive", "Actual sensitive"],
                     columns=["Predicted non-sensitive", "Predicted sensitive"]),
        use_container_width=True,
    )
    st.subheader("Dataset preview")
    st.dataframe(dataset.head(10), use_container_width=True)
    st.info(
        "A single random split on a small dataset is not a reliable estimate of generalisation. "
        "For serious evaluation, collect a larger, representative, consented dataset and use cross-validation."
    )

st.divider()
st.caption("CipherGuard • Academic prototype • AES-GCM provides confidentiality and tamper detection; the ML model is a decision aid, not a security boundary.")
