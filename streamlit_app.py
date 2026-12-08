python -c "from pathlib import Path; code = '''import os
import re
import cv2
import math
import urllib.parse
import numpy as np
from PIL import Image

import torch
import torch.nn as nn
from torchvision import models, transforms
import easyocr
import streamlit as st

st.set_page_config(page_title=\"DeepShield AI\", page_icon=\"🛡️\", layout=\"wide\")

COMMON_PASSWORDS = {
    '123456', 'password', '123456789', '12345678', '12345', 'qwerty',
    'abc123', 'password1', '111111', '123123', 'admin', 'letmein',
    'welcome', 'monkey', 'iloveyou', 'football', 'dragon', 'master'
}

SUSPICIOUS_KEYWORDS = [
    'verify', 'secure', 'account', 'update',
    'confirm', 'login', 'signin',
    'banking', 'suspended', 'urgent'
]

SUSPICIOUS_TLDS = [
    '.xyz', '.top', '.click',
    '.club', '.work', '.gq',
    '.tk', '.ml'
]

URL_SHORTENERS = [
    'bit.ly', 'tinyurl.com',
    'goo.gl', 't.co',
    'ow.ly', 'is.gd',
    'buff.ly'
]

TRANSFORM = transforms.Compose([
    transforms.Resize((224, 224)),
    transforms.ToTensor(),
    transforms.Normalize(mean=[0.485, 0.456, 0.406],
                         std=[0.229, 0.224, 0.225])
])

def build_model():
    model = models.resnet18(weights=None)
    num_features = model.fc.in_features
    model.fc = nn.Linear(num_features, 2)
    return model

@st.cache_resource(show_spinner=\"Loading Deepfake & OCR models...\")
def load_ai_engines():
    device = torch.device('cpu')
    base_dir = os.path.dirname(os.path.abspath(__file__))
    candidates = [
        os.path.join(base_dir, 'models', 'deepfake_model.pth'),
        os.path.join(base_dir, '..', 'models', 'deepfake_model.pth'),
    ]
    model_path = next((p for p in candidates if os.path.exists(p)), None)

    deepfake_model = build_model()
    weights_loaded = False
    if model_path:
        state = torch.load(model_path, map_location=device)
        deepfake_model.load_state_dict(state)
        weights_loaded = True
    deepfake_model.eval()

    ocr_reader = easyocr.Reader(['en'], gpu=False)
    return device, deepfake_model, weights_loaded, model_path, ocr_reader

def predict_deepfake(image, device, model):
    img_tensor = TRANSFORM(image).unsqueeze(0).to(device)
    with torch.no_grad():
        output = model(img_tensor)
        probs = torch.softmax(output, dim=1)
        confidence, predicted = torch.max(probs, 1)
    classes = ['fake', 'real']
    return classes[predicted.item()], float(confidence.item())

def extract_text_with_boxes(image, reader):
    img_array = np.array(image)
    results = reader.readtext(img_array)
    extracted_lines = [text for (_, text, _) in results]
    full_text = \" \".join(extracted_lines)
    return full_text, results, img_array

def detect_emails(text):
    cleaned = re.sub(r'\\s*@\\s*', '@', text)
    return re.findall(r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\\.[a-zA-Z]{2,}', cleaned)

def detect_phone_numbers(text):
    matches = re.findall(r'(?:\\+?\\d{1,3}[-.\\s]?)?\\(?\\d{3,5}\\)?[-.\\s]?\\d{3,4}[-.\\s]?\\d{3,4}', text)
    return [m.strip() for m in matches if len(re.sub(r'\\D', '', m)) >= 7]

def detect_urls(text):
    return re.findall(r'(?:https?://|www\\.)[^\\s]+', text)

def detect_api_keys(text):
    patterns = [r'AKIA[0-9A-Z]{16}', r'ghp_[A-Za-z0-9]{36}', r'sk-[A-Za-z0-9]{20,}', r'\\b[A-Za-z0-9_\\-]{32,}\\b']
    found = []
    for p in patterns:
        found.extend(re.findall(p, text))
    return list(set(found))

def detect_password_like(text):
    return re.findall(r'\\b(?:password|pwd|passcode)\\b\\s*[:=]\\s*(\\S+)', text, re.IGNORECASE)

def run_privacy_detection(text):
    return {
        'emails': detect_emails(text),
        'phone_numbers': detect_phone_numbers(text),
        'urls': detect_urls(text),
        'api_keys': detect_api_keys(text),
        'passwords': detect_password_like(text),
    }

def annotate_image(img_array, ocr_results, detections):
    annotated = img_array.copy()
    all_sensitive_items = []
    for items in detections.values():
        all_sensitive_items.extend(items)

    for (bbox, text, _) in ocr_results:
        is_sensitive = any(item in text or text in item for item in all_sensitive_items if item)
        color = (239, 68, 68) if is_sensitive else (75, 85, 99)
        thickness = 3 if is_sensitive else 1
        pts = [tuple(map(int, point)) for point in bbox]
        for i in range(4):
            cv2.line(annotated, pts[i], pts[(i + 1) % 4], color, thickness)
    return annotated

def calculate_risk_score(deepfake_label, deepfake_confidence, detections):
    score = 0.0
    breakdown = {}
    deepfake_points = deepfake_confidence * 40 if deepfake_label == 'fake' else 0.0
    score += deepfake_points
    breakdown['deepfake_risk'] = round(deepfake_points, 2)

    weights = {'emails': 10, 'phone_numbers': 10, 'urls': 3, 'api_keys': 20, 'passwords': 20}
    for category, weight in weights.items():
        count = len(detections.get(category, []))
        points = min(count * weight, weight * 2)
        score += points
        breakdown[category] = points

    score = min(score, 100.0)
    level = 'High' if score >= 70 else 'Medium' if score >= 35 else 'Low'
    return {'overall_score': round(score, 2), 'risk_level': level, 'breakdown': breakdown}

def redact_text(text, detections):
    redacted = text
    for _, items in detections.items():
        for item in items:
            if item:
                redacted = redacted.replace(item, '*' * len(item))
    return redacted

def check_password_strength(password):
    score = 0
    issues = []
    strengths = []

    length = len(password)
    words = re.split(r'[-_\\s]+', password)
    is_passphrase = len(words) >= 4 and all(len(w) >= 3 for w in words) and length >= 16

    if is_passphrase:
        score += 40
        strengths.append(f\"Recognized as a strong passphrase ({len(words)} words)\")
    elif length >= 12:
        score += 30
        strengths.append(f\"Good length ({length} characters)\")
    elif length >= 8:
        score += 15
        issues.append(f\"Only {length} characters — aim for 12+ for stronger protection\")
    else:
        issues.append(f\"Too short ({length} characters) — use at least 8, ideally 12+\")

    has_lower = bool(re.search(r'[a-z]', password))
    has_upper = bool(re.search(r'[A-Z]', password))
    has_digit = bool(re.search(r'\\d', password))
    has_symbol = bool(re.search(r'[!@#$%^&*(),.?\":{}|<>_\\-+=]', password))

    variety_count = sum([has_lower, has_upper, has_digit, has_symbol])
    score += variety_count * 15

    if has_upper:
        strengths.append(\"Contains uppercase letters\")
    else:
        issues.append(\"Missing uppercase letters (A-Z)\")

    if has_lower:
        strengths.append(\"Contains lowercase letters\")
    else:
        issues.append(\"Missing lowercase letters (a-z)\")

    if has_digit:
        strengths.append(\"Contains numbers\")
    else:
        issues.append(\"Missing numbers (0-9)\")

    if has_symbol:
        strengths.append(\"Contains special characters\")
    else:
        issues.append(\"Missing special characters (!@#$% etc.)\")

    is_common = password.lower() in COMMON_PASSWORDS
    if is_common:
        score = min(score, 10)
        issues.insert(0, \"This is one of the most commonly breached passwords in the world\")

    if re.search(r'(.)\\1{2,}', password):
        score -= 10
        issues.append(\"Contains repeated characters (e.g. 'aaa', '111')\")

    sequences = ['0123456789', 'abcdefghijklmnopqrstuvwxyz', 'qwertyuiop']
    if any(seq[i:i+3] in password.lower() for seq in sequences for i in range(len(seq) - 2)):
        score -= 10
        issues.append(\"Contains a predictable sequence (e.g. 'abc', '123', 'qwe')\")

    charset_size = (26 if has_lower else 0) + (26 if has_upper else 0) + (10 if has_digit else 0) + (32 if has_symbol else 0)
    if is_passphrase:
        charset_size = max(charset_size, 26)
    charset_size = max(charset_size, 1)
    entropy_bits = round(length * math.log2(charset_size), 1)
    score = max(0, min(100, score))

    rating = 'Very Strong' if score >= 80 else 'Strong' if score >= 60 else 'Fair' if score >= 35 else 'Weak'

    combinations = charset_size ** length
    seconds = combinations / 1_000_000_000 / 2
    if seconds < 1:
        crack_time = \"Instantly\"
    elif seconds < 60:
        crack_time = f\"{seconds:.0f} seconds\"
    elif seconds < 3600:
        crack_time = f\"{seconds/60:.0f} minutes\"
    elif seconds < 86400:
        crack_time = f\"{seconds/3600:.0f} hours\"
    elif seconds < 31536000:
        crack_time = f\"{seconds/86400:.0f} days\"
    elif seconds < 31536000 * 100:
        crack_time = f\"{seconds/31536000:.0f} years\"
    else:
        crack_time = \"Centuries+\"

    if not issues:
        issues.append(\"No issues detected — this is a strong password!\")

    return {
        'score': score,
        'rating': rating,
        'issues': issues,
        'strengths': strengths,
        'crack_time': crack_time,
        'entropy_bits': entropy_bits
    }

def check_url_safety(url):
    score = 100
    flags = []

    if not url.startswith(('http://', 'https://')):
        url = 'http://' + url

    parsed = urllib.parse.urlparse(url)
    domain = parsed.netloc.lower()
    full_url_lower = url.lower()
    domain_no_port = domain.split(':')[0]

    if re.match(r'^\\d{1,3}(\\.\\d{1,3}){3}$', domain_no_port):
        score -= 35
        flags.append(\"Uses a raw IP address instead of a domain name\")

    subdomain_count = domain_no_port.count('.')
    if subdomain_count >= 3:
        score -= 20
        flags.append(f\"Unusually complex domain structure ({subdomain_count} subdomains)\")

    found_keywords = [kw for kw in SUSPICIOUS_KEYWORDS if kw in full_url_lower]
    if found_keywords:
        score -= 15
        flags.append(f\"Contains suspicious keywords: {', '.join(found_keywords)}\")

    for tld in SUSPICIOUS_TLDS:
        if domain_no_port.endswith(tld):
            score -= 20
            flags.append(f\"Uses suspicious TLD: {tld}\")
            break

    is_shortener = any(short in domain_no_port for short in URL_SHORTENERS)
    if is_shortener:
        score -= 15
        flags.append(\"Uses a URL shortener\")

    if parsed.scheme != 'https':
        score -= 10
        flags.append(\"Does not use HTTPS\")

    if '@' in url:
        score -= 25
        flags.append(\"Contains @ symbol which may disguise destination\")

    score = max(0, min(100, score))
    verdict = \"Safe\" if score >= 80 else \"Caution\" if score >= 50 else \"Dangerous\"
    if not flags:
        flags.append(\"No obvious red flags detected\")

    return {
        'score': score,
        'verdict': verdict,
        'flags': flags,
        'domain': domain_no_port
    }

st.title(\"🛡️ DeepShield AI\")
st.caption(\"Deepfake Detection, OCR Sensitive Data Scanner, Password Strength & URL Safety\")

device, deepfake_model, weights_loaded, model_path, ocr_reader = load_ai_engines()
if not weights_loaded:
    st.warning(\"`models/deepfake_model.pth` not found; running ResNet-18 with uninitialized weights.\")

tab1, tab2, tab3, tab4 = st.tabs([
    \"🖼️ Image & OCR Analysis\",
    \"📝 Text Privacy Scanner\",
    \"🔑 Password Checker\",
    \"🔗 URL Safety Checker\"
])

with tab1:
    uploaded_file = st.file_uploader(\"Upload an image to analyze\", type=[\"png\", \"jpg\", \"jpeg\", \"webp\"])
    if uploaded_file is not None:
        image = Image.open(uploaded_file).convert(\"RGB\")
        st.image(image, caption=\"Uploaded Image\", use_container_width=True)

        if st.button(\"Analyze Image\", type=\"primary\"):
            with st.spinner(\"Running deepfake & OCR analysis...\"):
                df_label, df_conf = predict_deepfake(image, device, deepfake_model)
                extracted_text, ocr_results, img_array = extract_text_with_boxes(image, ocr_reader)
                detections = run_privacy_detection(extracted_text)
                risk = calculate_risk_score(df_label, df_conf, detections)
                annotated = annotate_image(img_array, ocr_results, detections)

            c1, c2, c3 = st.columns(3)
            c1.metric(\"Deepfake Prediction\", \"Deepfake\" if df_label == \"fake\" else \"Authentic\", f\"{df_conf*100:.1f}% conf\")
            c2.metric(\"Overall Risk Score\", f\"{risk['overall_score']}/100\", risk[\"risk_level\"])
            c3.metric(\"Sensitive Items Found\", sum(len(v) for v in detections.values()))

            st.image(annotated, caption=\"Annotated OCR & Sensitive Regions (Red = Sensitive)\", use_container_width=True)
            st.subheader(\"Extracted Text\")
            st.write(extracted_text if extracted_text else \"No text detected.\")
            st.subheader(\"Detected Sensitive Entities\")
            st.json(detections)
            st.subheader(\"Risk Breakdown\")
            st.json(risk[\"breakdown\"])

with tab2:
    raw_text = st.text_area(\"Paste text to scan for PII, API keys, or credentials\", height=180)
    if st.button(\"Scan Text\", type=\"primary\"):
        detections = run_privacy_detection(raw_text)
        total_found = sum(len(v) for v in detections.values())
        risk_score = min(total_found * 15, 100)
        risk_level = 'High' if risk_score >= 70 else 'Medium' if risk_score >= 35 else 'Low'
        redacted = redact_text(raw_text, detections)

        st.metric(\"Risk Score\", f\"{risk_score}/100\", f\"{risk_level} ({total_found} items)\")
        st.subheader(\"Redacted Text\")
        st.code(redacted, language=None)
        st.subheader(\"Detections\")
        st.json(detections)

with tab3:
    pwd = st.text_input(\"Enter a password to evaluate\", type=\"password\")
    if st.button(\"Check Password\", type=\"primary\"):
        res = check_password_strength(pwd)
        c1, c2, c3 = st.columns(3)
        c1.metric(\"Rating\", res[\"rating\"], f\"Score: {res['score']}/100\")
        c2.metric(\"Estimated Crack Time\", res[\"crack_time\"])
        c3.metric(\"Entropy\", f\"{res['entropy_bits']} bits\")

        if res[\"strengths\"]:
            st.success(\"Strengths: \" + \" • \".join(res[\"strengths\"]))
        if res[\"issues\"]:
            st.warning(\"Notes: \" + \" • \".join(res[\"issues\"]))

with tab4:
    url_input = st.text_input(\"Enter a URL to check\", placeholder=\"https://example.com\")
    if st.button(\"Check URL\", type=\"primary\"):
        if url_input.strip():
            res = check_url_safety(url_input.strip())
            c1, c2 = st.columns(2)
            c1.metric(\"Verdict\", res[\"verdict\"], f\"Score: {res['score']}/100\")
            c2.metric(\"Domain\", res[\"domain\"])
            st.write(\"**Flags:**\")
            for f in res[\"flags\"]:
                st.write(f\"- {f}\")
        else:
            st.info(\"Please enter a URL first.\")
'''; Path('streamlit_app.py').write_text(code, encoding='utf-8')"
