🛡️ DeepShield — AI-Powered Deepfake & Privacy Risk Detection System

DeepShield is a professional, cybersecurity web platform built as a capstone project for the NVIDIA AI GPU Summer Internship. It combines a self-trained deep learning model with rule-based security heuristics and user management to give users a single suite for checking images, text, passwords, and URLs for privacy and security risks.

Live demo stack: Flask (Python) + SQLAlchemy (SQLite) + Flask-Login + Flask-WTF + custom HTML5/CSS3/JS frontend, powered by PyTorch ResNet18 deepfake classifier and EasyOCR for text extraction.

---

✨ What It Does

DeepShield is organized into four core security tools backed by a secure User Management & Scan History engine:

| Tool | Engine Type | Capability |
| :--- | :--- | :--- |
| 🖼️ **Deepfake Detection** | ✅ **AI-Powered** | Detects synthetic vs. real face images (ResNet18), extracts text via EasyOCR, flags sensitive PII, and annotates bounding boxes directly on the image. |
| 📝 **Text Privacy Scanner** | ❌ **Rule-Based** | Scans pasted text for leaked emails, phone numbers, URLs, API keys, and credentials — generating a one-click redacted version. |
| 🔑 **Password Security** | ❌ **Rule-Based** | Computes entropy (bits) and crack time, checks common breach lists, identifies passphrases, and audits character variety. |
| 🔗 **URL Safety Analyzer** | ❌ **Heuristic** | Detects phishing indicators: raw IP addresses, subdomains, suspicious TLDs, URL shorteners, missing HTTPS, and disguised `@` links. |

---

🔒 Authentication & User Management

DeepShield transforms demo functionality into a multi-tenant SaaS cybersecurity platform:
- **User Authentication**: Register (`/register`) and Sign-In (`/login`) powered by Flask-Login and Werkzeug PBKDF2 password hashing.
- **Route Protection**: All security tools (`/dashboard`, `/image`, `/text`, `/password`, `/url`, `/profile`) are protected via `@login_required`.
- **Automatic History Recording**: Every scan performed by an authenticated user is saved in `users.db` (`ScanHistory` model) with timestamp, risk score, and result.
- **Real-Time Security Dashboard**: Interactive overview with account details, actual database statistics (Total Scans, Deepfakes Detected, Privacy Risks, Weak Passwords, Dangerous URLs), and a 10-item Recent Activity table.
- **User Profile Page (`/profile`)**: Displays user details, membership date, and total scans performed.
- **Enterprise Security**: Session cookies hardened (`HTTPOnly`, `SameSite=Lax`) and CSRF Protection enforced with Flask-WTF.

---

🧠 The Deepfake Detection Model

- **Architecture**: ResNet18 (ImageNet-pretrained), transfer learning — early layers frozen, final layer replaced with a 2-class (Real/Fake) output.
- **Dataset**: 140k Real and Fake Faces (StyleGAN-generated fakes), subset of 8,000 train / 2,000 val / 2,000 test images used for rapid training iterations.
- **Training**: 5 epochs, Adam optimizer, final layer (~1,026 parameters) trainable.
- **Result**: 78.6% test accuracy, 77.7% F1-score. Fake-class recall ≈ 83% (biased toward flagging fakes to minimize security false-negatives).

### Benchmark Comparison

| Model | Test Accuracy |
| :--- | :--- |
| **Our Fine-Tuned ResNet18** | **78.6%** |
| Hugging Face Pretrained Baseline (`dima806/deepfake_vs_real`) | 56.0% (~chance level) |

---

🏗️ Tech Stack

- **Model Training**: PyTorch, torchvision, scikit-learn, Google Colab (GPU)
- **Backend & Database**: Flask, Flask-Login, Flask-SQLAlchemy (SQLite), Flask-WTF, Werkzeug, OpenCV, EasyOCR, NumPy, Pillow
- **Frontend**: Custom HTML5, CSS3 (Vanilla Dark Mode + Glassmorphism), JavaScript (ES6+ AJAX)

---

📁 Project Structure

```
DeepShield/
├── models/
│   └── deepfake_model.pth        # trained ResNet18 weights
├── backend/
│   ├── app.py                    # Flask server, auth routes & API endpoints
│   ├── models.py                 # SQLAlchemy User & ScanHistory models
│   ├── users.db                  # SQLite database
│   ├── requirements.txt          # Python dependencies
│   ├── templates/
│   │   ├── index.html            # Landing page
│   │   ├── login.html            # Sign-In page
│   │   ├── register.html         # Registration page
│   │   ├── dashboard.html        # Main Security Dashboard & Activity
│   │   ├── profile.html          # User Profile page
│   │   ├── image.html            # Deepfake Detection tool
│   │   ├── text.html             # Text Scanner tool
│   │   ├── password.html         # Password Security tool
│   │   └── url.html              # URL Analyzer tool
│   └── static/
│       ├── style.css             # Main design system stylesheet
│       ├── ds-core.js            # Core JS (particles, sidebar, CSRF)
│       ├── script.js             # Image analysis AJAX
│       ├── text.js               # Text scanner AJAX
│       ├── password.js           # Password checker AJAX
│       └── url.js                # URL analyzer AJAX
├── requirements.txt              # Root dependencies
└── README.md
```

---

▶️ Running Locally

1. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
2. Launch the Flask application:
   ```bash
   python backend/app.py
   ```
3. Open `http://127.0.0.1:5000` in your browser. Register an account and sign in to access the security suite.

---

👤 Author

Nitin yadav
*NVIDIA AI GPU Summer Internship Capstone Project*
