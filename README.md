# CipherGuard — ML-Assisted Symmetric Message Protection

CipherGuard is an educational cybersecurity project that combines a small text-classification model with authenticated symmetric encryption. It includes a browser-based graphical interface built with Streamlit.

> **Important:** This is an academic prototype, not a production data-loss-prevention system. Its sample dataset is small and the classifier can misclassify messages. Never enter real secrets into the demonstration.

## What the application does

1. A user enters a sample message in the GUI.
2. A TF-IDF + Multinomial Naive Bayes pipeline estimates whether it is sensitive.
3. If the message is classified as sensitive, the application can encrypt it.
4. AES-256-GCM encrypts the message and authenticates it, detecting tampering.
5. The recipient uses the matching key and encrypted JSON envelope to decrypt the message.
6. A model-insights page shows hold-out metrics and a preview of the training data.

The classifier is a decision aid only. Encryption should not depend solely on a model prediction: the GUI also allows the user to encrypt a message even when the model does not flag it.

## Architecture

```text
User
 |
 v
Streamlit GUI (app.py)
 |                         |
 v                         v
ML classification       User-selected protection
(TF-IDF + Naive Bayes)       |
 |                           v
Sensitive? ------------> AES-256-GCM
 |                           |
 v                           v
Classification result     JSON envelope + separate key
                             |
                             v
                       Authenticated decryption
```

### Main components

| File | Responsibility |
|---|---|
| `app.py` | Streamlit GUI: protect, decrypt, and model-insights pages |
| `security_engine.py` | Dataset validation, ML pipeline, prediction, key generation, encryption and decryption |
| `message.csv` | Small labelled demonstration dataset (`message`, `label`) |
| `tests/test_security_engine.py` | Automated tests for encryption, decryption and tamper detection |
| `Project.ipynb` | Companion notebook for understanding the corrected ML workflow |

## Machine-learning workflow

- **Input:** message text.
- **TF-IDF:** converts text into numerical features based on word importance.
- **Multinomial Naive Bayes:** predicts label 0 (non-sensitive) or 1 (sensitive).
- **Evaluation:** a stratified train/test split is made before fitting the pipeline. This prevents the vectorizer from learning vocabulary from the test set.
- **Metrics:** accuracy, precision, recall, F1-score and a confusion matrix.

The dataset is deliberately small for demonstration. Accuracy on one hold-out split is not proof that the model will work on new users, languages, or real-world messages. Expand and independently validate the dataset before drawing conclusions.

## Encryption design

CipherGuard uses **AES-256-GCM**, an authenticated encryption mode.

- A fresh random 256-bit key is generated for each protected message.
- A fresh 96-bit nonce is generated for each encryption.
- The encrypted JSON envelope contains the algorithm, version, nonce and ciphertext (including the authentication tag).
- The key is displayed separately and must be stored securely.
- Decryption fails if the key is wrong or the ciphertext has been changed.

**Never reuse a nonce with the same AES-GCM key.** Do not commit real encryption keys, passwords, or confidential messages to Git.

## Setup

Python 3.10 or newer is recommended.

### 1. Clone the repository

```bash
git clone https://github.com/shekidele/ML-SymmetricEncryption.git
cd ML-SymmetricEncryption
```

### 2. Create and activate a virtual environment

Windows PowerShell:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

macOS / Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Install dependencies

```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### 4. Run the application

```bash
streamlit run app.py
```

Streamlit prints a local URL, normally `http://localhost:8501`. Open it in your browser.

## Run tests

```bash
pytest -q
```

## Limitations and responsible use

- The sample dataset is small and may not represent actual sensitive communication.
- The model can produce false positives and false negatives.
- A message classified as non-sensitive may still contain confidential information.
- The app is a local educational demonstration; it does not provide user accounts, network transport security, key escrow, secure key exchange, audit logging, or enterprise access control.
- The sample key download is provided for learning. In a real system, use a managed key vault or another reviewed key-management design and never store keys beside ciphertext.
- Do not use this project to make automated decisions about people or to claim regulatory compliance.

## Learning objectives

After running the project, a learner should be able to explain the difference between classification and encryption, describe how TF-IDF and Naive Bayes work at a high level, identify why data leakage matters, explain authenticated encryption, and demonstrate why a wrong key or modified ciphertext must be rejected.

## License

No license is currently specified. Add an appropriate open-source license before inviting external contributions.
