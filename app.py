import base64
import hmac
import html
import math
import threading
import time
import uuid
import wave
from collections import Counter
from io import BytesIO

import numpy as np
import qrcode
import streamlit as st

st.set_page_config(
    page_title="CSSD Christmas Party Game 2026",
    page_icon="🎄",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# =====================================================================
# CONFIG
# =====================================================================
QUESTION_DURATION = 30          # seconds per question
DEFAULT_APP_URL = "https://department-fun-game-hapsa34ctyncyneasdkdc8.streamlit.app"
MAX_PLAYERS = 200               # hard cap so a runaway QR scan can't flood the game
MAX_NAME_LEN = 24               # keeps pills and bars readable on the projector
MIN_PLAYERS_TO_START = 2
ALLOW_SELF_VOTE = False         # set True if players may vote for themselves
ALLOW_LATE_JOIN = True          # people who arrive late can still join mid-game
PLAYER_REFRESH_SEC = 1          # how often each phone polls the shared state
HOST_REFRESH_SEC = 1            # how often the projector polls the shared state


def _load_host_pin() -> str:
    """Use HOST_PIN from .streamlit/secrets.toml (or Streamlit Cloud secrets) if set."""
    try:
        return str(st.secrets["HOST_PIN"])
    except Exception:
        return "9812"


HOST_PIN = _load_host_pin()

# =====================================================================
# BUILT-IN CHRISTMAS MUSIC SYNTHESIZER (numpy = ~100x faster than a Python loop)
# =====================================================================
SAMPLE_RATE = 22050
NOTES_FREQ = {
    "C4": 261.63, "D4": 293.66, "E4": 329.63, "F4": 349.23, "F#4": 369.99,
    "G4": 392.00, "A4": 440.00, "B4": 493.88,
    "C5": 523.25, "D5": 587.33, "E5": 659.25, "F5": 698.46, "G5": 783.99,
    "REST": 0.0,
}

JINGLE_MELODY = [
    ("E5", 1), ("E5", 1), ("E5", 2),
    ("E5", 1), ("E5", 1), ("E5", 2),
    ("E5", 1), ("G5", 1), ("C5", 1.5), ("D5", 0.5), ("E5", 3), ("REST", 1),
    ("F5", 1), ("F5", 1), ("F5", 1.5), ("F5", 0.5),
    ("F5", 1), ("E5", 1), ("E5", 1), ("E5", 0.5), ("E5", 0.5),
    ("E5", 1), ("D5", 1), ("D5", 1), ("E5", 1), ("D5", 2), ("G5", 2),
    ("E5", 1), ("E5", 1), ("E5", 2),
    ("E5", 1), ("E5", 1), ("E5", 2),
    ("E5", 1), ("G5", 1), ("C5", 1.5), ("D5", 0.5), ("E5", 3), ("REST", 1),
    ("F5", 1), ("F5", 1), ("F5", 1.5), ("F5", 0.5),
    ("F5", 1), ("E5", 1), ("E5", 1), ("E5", 1),
    ("G5", 1), ("G5", 1), ("F5", 1), ("D5", 1), ("C5", 3), ("REST", 1),
    ("D4", 1), ("G4", 1), ("G4", 0.5), ("A4", 0.5), ("G4", 0.5), ("F#4", 0.5),
    ("E4", 1), ("E4", 1), ("E4", 1),
    ("A4", 1), ("A4", 0.5), ("B4", 0.5), ("A4", 0.5), ("G4", 0.5),
    ("F#4", 1), ("D4", 1), ("D4", 1),
    ("B4", 1), ("B4", 0.5), ("C5", 0.5), ("B4", 0.5), ("A4", 0.5),
    ("G4", 1), ("E4", 1), ("D4", 0.5), ("D4", 0.5),
    ("E4", 1), ("A4", 1), ("F#4", 1), ("G4", 2.5), ("REST", 1.5),
]

WINNER_FANFARE = [
    ("C5", 0.5), ("E5", 0.5), ("G5", 0.5), ("C5", 0.5),
    ("E5", 0.5), ("G5", 1.8), ("REST", 0.2),
]


def _synth_wav_bytes(melody, beat_sec, volume) -> bytes:
    chunks = []
    for note, beats in melody:
        dur = beats * beat_sec
        n = int(SAMPLE_RATE * dur)
        freq = NOTES_FREQ.get(note, 0.0)
        if n <= 0:
            continue
        if freq == 0.0:
            chunks.append(np.zeros(n))
            continue
        idx = np.arange(n)
        t = idx / SAMPLE_RATE
        env = np.minimum(1.0, idx / (0.008 * SAMPLE_RATE)) * np.exp(-3.2 * t / max(dur, 0.15))
        tone = (
            0.68 * np.sin(2 * np.pi * freq * t)
            + 0.22 * np.sin(2 * np.pi * freq * 2 * t)
            + 0.10 * np.sin(2 * np.pi * freq * 3 * t)
        )
        chunks.append(volume * env * tone)
    signal = np.concatenate(chunks) if chunks else np.zeros(1)
    pcm = np.clip(signal * 32767, -32767, 32767).astype("<i2")

    buf = BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(pcm.tobytes())
    return buf.getvalue()


@st.cache_resource
def build_christmas_audio():
    bgm = _synth_wav_bytes(JINGLE_MELODY, beat_sec=0.24, volume=0.25)
    fanfare = _synth_wav_bytes(WINNER_FANFARE, beat_sec=0.18, volume=0.35)
    return {
        "bgm_bytes": bgm,  # served through st.audio (a URL, not resent on every rerun)
        "fanfare_b64": base64.b64encode(fanfare).decode("ascii"),  # tiny, inlined
    }


AUDIO = build_christmas_audio()

# =====================================================================
# QUESTIONS + MATCHING ANIMATIONS
# =====================================================================
QUESTIONS_DATA = [
    {
        "en": "Who always shows up the moment snacks arrive?",
        "si": "කෑම එකක් ගෙනාව ගමන් ඉවෙන් වගේ මුලින්ම එතැනට එන්නේ කවුද?",
        "icons": ["🍕", "🍔", "🍩", "🍗", "🍰"],
        "anim": "snackBounce",
        "badge": "🍕 Snack Radar Alert!",
    },
    {
        "en": "Who disappears the second office hours end?",
        "si": "ඔෆිස් ඉවර වෙන වෙලාවට හරියටම අතුරුදහන් වෙන්නේ කවුද?",
        "icons": ["🏃‍♂️", "💨", "🕟", "🚪", "⚡"],
        "anim": "zoomAcross",
        "badge": "🕟 4:45 PM Ninja!",
    },
    {
        "en": "Who looks the busiest while doing nothing?",
        "si": "මොකුත් නොකර ගොඩක් බිසී වගේ පෙන්නන්නේ කවුද?",
        "icons": ["💻", "🧐", "☕", "📊", "😴"],
        "anim": "wiggleFloat",
        "badge": "💻 Master of Pretending!",
    },
    {
        "en": "Who makes confident predictions that always turn out completely wrong?",
        "si": "ලොකු විශ්වාසයකින් අනාවැකි කියලා හැමදාම ඒකේ අනිත් පැත්ත වෙන්නේ කාටද?",
        "icons": ["🔮", "📉", "🤷‍♂️", "❌", "🎲"],
        "anim": "spinWobble",
        "badge": "🔮 Broken Crystal Ball!",
    },
    {
        "en": "Who always has an \"urgent family function\" on office trip days?",
        "si": "ඔෆිස් ට්‍රිප් එකක් දාපු ගමන් \"හදිසි ගෙදර වැඩක්\" වැටෙන්නේ කාටද?",
        "icons": ["🚌", "🎭", "🏠", "📵", "🙈"],
        "anim": "wiggleFloat",
        "badge": "🚌 Trip Escape Artist!",
    },
    {
        "en": "Who suddenly has free time the second a girl asks for help?",
        "si": "ගෑනු ළමයෙක් උදව්වක් ඉල්ලපු ගමන් හදිසියේම ෆ්‍රී වෙන්නේ කවුද?",
        "icons": ["🦸‍♂️", "💘", "✨", "🌹", "😍"],
        "anim": "heartBeat",
        "badge": "💘 Instant Superhero!",
    },
    {
        "en": "Which teammate would you want with you on a deserted island?",
        "si": "පාලු දූපතක තනි වුණොත් ඔයා ළඟින්ම තියාගන්න කැමති කාවද?",
        "icons": ["🏝️", "🌊", "🥥", "⛵", "🦀"],
        "anim": "waveSway",
        "badge": "🏝️ Island Survival Partner!",
    },
    {
        "en": "Whose smile or laugh can instantly fix a stressful day?",
        "si": "හිනාවෙන් හරි කතාවෙන් හරි ඔෆිස් එකේ ස්ට්‍රෙස් එක නැති කරන්නේ කවුද?",
        "icons": ["😂", "🌞", "💖", "🌈", "😊"],
        "anim": "heartBeat",
        "badge": "🌞 Stress Buster!",
    },
    {
        "en": "Who is always the first to drop everything and help a teammate?",
        "si": "තමන්ගේ වැඩේ පැත්තකින් තියලා හැමෝටම උදව් කරන්න දුවගෙන එන්නේ කවුද?",
        "icons": ["🤝", "🚀", "🌟", "🛟", "🙌"],
        "anim": "snackBounce",
        "badge": "🤝 Ultimate Team Player!",
    },
    {
        "en": "Who quietly handles the hardest tasks without complaining?",
        "si": "කිසිම කෙඳිරියක් නැතුව අමාරුම වැඩ ටික කරලා දෙන්නේ කවුද?",
        "icons": ["💪", "🛠️", "🏅", "🔥", "🦁"],
        "anim": "heartBeat",
        "badge": "💪 Silent Legend!",
    },
    {
        "en": "👑 CSSD King 2026 👑",
        "si": "2026 CSSD රජු කවුද?",
        "icons": ["👑", "🤴", "✨", "🏆", "🦁"],
        "anim": "crownGlow",
        "badge": "👑 Royal Award 2026",
    },
    {
        "en": "👑 CSSD Queen 2026 👑",
        "si": "2026 CSSD රැජින කවුද?",
        "icons": ["👑", "👸", "💎", "✨", "🌹"],
        "anim": "crownGlow",
        "badge": "💎 Royal Award 2026",
    },
    {
        "en": "🍻 CSSD Best Drinker of 2026 🍻",
        "si": "2026 CSSD හොඳම බීමත්ම සාමාජිකයා!",
        "icons": ["🍻", "🥂", "🍷", "🍹", "🎉"],
        "anim": "cheersClink",
        "badge": "🍻 Cheers Champion 2026",
    },
    {
        "en": "💃 CSSD Best Dancer of 2026 🕺",
        "si": "2026 CSSD හොඳම නර්තන ශිල්පියා!",
        "icons": ["💃", "🕺", "🪩", "🎶", "🔥"],
        "anim": "danceGroove",
        "badge": "🪩 Dance Floor Star 2026",
    },
    {
        "en": "🎤 CSSD Best Singer of 2026 🎶",
        "si": "2026 CSSD හොඳම ගායකයා හෝ ගායිකාව!",
        "icons": ["🎤", "🎶", "🎵", "🎸", "🌟"],
        "anim": "snackBounce",
        "badge": "🎤 Golden Voice 2026",
    },
]
TOTAL_Q = len(QUESTIONS_DATA)

# =====================================================================
# FESTIVE CHRISTMAS CSS (DARK/LIGHT MODE SAFE)
# =====================================================================
st.markdown("""
<style>
.block-container {
    color-scheme: light !important;
    background: #fffbf5 !important;
    border-radius: 28px;
    border: 4px solid #f8b229;
    box-shadow: 0 0 35px rgba(248, 178, 41, 0.35), 0 20px 55px rgba(0, 0, 0, 0.5);
    margin-top: 2.2rem;
    margin-bottom: 2rem;
    position: relative;
    z-index: 5;
    color: #1e272e !important;
}

.block-container h1,
.block-container h2,
.block-container h3,
.block-container h4 {
    color: #8b0000 !important;
    font-weight: 900 !important;
}
.block-container p,
.block-container li,
.block-container label,
.block-container [data-testid="stWidgetLabel"] p {
    color: #1e272e !important;
}
.block-container [data-testid="stCaptionContainer"] p,
.block-container small {
    color: #4a5568 !important;
    font-weight: 600 !important;
}
.block-container hr {
    border-color: #e2d9c8 !important;
}

/* Custom High-Contrast Notice Boxes (Immune to Streamlit Dark Mode!) */
.xmas-notice {
    padding: 14px 18px;
    border-radius: 14px;
    font-weight: 800;
    font-size: 1.05rem;
    margin: 10px 0;
    line-height: 1.4;
}
.xmas-notice-success {
    background: #e6f7ed !important;
    color: #0d5c2f !important;
    border: 2px solid #2ecc71 !important;
}
.xmas-notice-info {
    background: #eef6ff !important;
    color: #104e8b !important;
    border: 2px solid #54a0ff !important;
}
.xmas-notice-warn {
    background: #fff4e5 !important;
    color: #8a4b00 !important;
    border: 2px solid #ff9f43 !important;
}
.xmas-notice-error {
    background: #ffeaea !important;
    color: #960000 !important;
    border: 2px solid #ff4d4d !important;
}

/* Lock Streamlit Alert Boxes too as backup */
.block-container [data-testid="stAlert"] {
    background-color: #eef6ff !important;
    color: #1e272e !important;
    border: 2px solid #165b33 !important;
    border-radius: 14px !important;
}
.block-container [data-testid="stAlert"] p {
    color: #1e272e !important;
    font-weight: 700 !important;
}

/* Lock Text Inputs */
.block-container input[type="text"],
.block-container input[type="password"] {
    background-color: #ffffff !important;
    color: #1e272e !important;
    -webkit-text-fill-color: #1e272e !important;
    border: 2px solid #165b33 !important;
    border-radius: 12px !important;
    font-weight: 700 !important;
    caret-color: #bb2528 !important;
}
.block-container [data-baseweb="input"],
.block-container [data-baseweb="base-input"] {
    background-color: #ffffff !important;
    border-radius: 12px !important;
}

/* Lock Secondary Buttons & Form Submit Buttons */
.block-container button[kind="secondary"],
.block-container [data-testid="stFormSubmitButton"] button {
    background: linear-gradient(135deg, #ffffff, #fff5e4) !important;
    color: #165b33 !important;
    border: 2px solid #165b33 !important;
    border-radius: 14px !important;
    font-weight: 800 !important;
    font-size: 1.05rem !important;
    box-shadow: 0 4px 10px rgba(0,0,0,0.08) !important;
}
.block-container button[kind="secondary"] p,
.block-container [data-testid="stFormSubmitButton"] button p {
    color: #165b33 !important;
    font-weight: 800 !important;
}
.block-container button[kind="secondary"]:hover,
.block-container [data-testid="stFormSubmitButton"] button:hover {
    background: linear-gradient(135deg, #165b33, #1e824c) !important;
    color: #ffffff !important;
    border-color: #f8b229 !important;
}
.block-container button[kind="secondary"]:hover p,
.block-container [data-testid="stFormSubmitButton"] button:hover p {
    color: #ffffff !important;
}

/* Lock Primary Action Buttons & Disabled State */
.block-container button[kind="primary"] {
    background: linear-gradient(135deg, #bb2528, #e74c3c) !important;
    color: #ffffff !important;
    border: 2px solid #f8b229 !important;
    border-radius: 16px !important;
    font-weight: 900 !important;
    box-shadow: 0 6px 18px rgba(187, 37, 40, 0.35) !important;
}
.block-container button[kind="primary"] p {
    color: #ffffff !important;
    font-weight: 900 !important;
}
.block-container button:disabled {
    background: #d8d2c7 !important;
    color: #6b6b6b !important;
    border: 2px solid #bfb8ab !important;
    opacity: 0.85 !important;
}
.block-container button:disabled p {
    color: #555555 !important;
}

/* Deep Christmas Winter Gradient Background */
.stApp {
    background: radial-gradient(circle at top, #1b4d3e 0%, #0b291e 40%, #5c0a0a 80%, #2b0505 100%) !important;
    background-size: 300% 300%;
    animation: xmasSky 18s ease infinite;
}
@keyframes xmasSky {
    0% { background-position: 0% 0%; }
    50% { background-position: 100% 100%; }
    100% { background-position: 0% 0%; }
}

/* Twinkling Christmas Fairy Lights Bar */
.lights-strand {
    position: fixed;
    top: 0; left: 0; width: 100%;
    display: flex; justify-content: space-around;
    padding: 6px 0;
    z-index: 999;
    pointer-events: none;
}
.bulb {
    width: 16px; height: 22px;
    border-radius: 50% 50% 50% 50% / 40% 40% 60% 60%;
    animation: twinkle 1.4s infinite alternate;
}
.bulb.red { background: #ff3b3b; box-shadow: 0 0 14px #ff3b3b; animation-delay: 0s; }
.bulb.gold { background: #ffd93d; box-shadow: 0 0 14px #ffd93d; animation-delay: 0.35s; }
.bulb.green { background: #2ecc71; box-shadow: 0 0 14px #2ecc71; animation-delay: 0.7s; }
.bulb.blue { background: #48dbfb; box-shadow: 0 0 14px #48dbfb; animation-delay: 1.05s; }
@keyframes twinkle {
    0% { opacity: 0.45; transform: scale(0.9); }
    100% { opacity: 1; transform: scale(1.18); }
}

/* Falling Snow + Flying Santa Sleigh */
.snow-bg {
    position: fixed;
    top: 0; left: 0; width: 100%; height: 100%;
    pointer-events: none; overflow: hidden; z-index: 1;
}
.flake {
    position: absolute; top: -60px; color: white; opacity: 0.9;
    animation: snowFall linear infinite;
}
@keyframes snowFall {
    0% { transform: translateY(0) translateX(0) rotate(0deg); opacity: 0; }
    10% { opacity: 0.95; }
    50% { transform: translateY(55vh) translateX(30px) rotate(180deg); }
    100% { transform: translateY(112vh) translateX(-25px) rotate(360deg); opacity: 0; }
}
.santa-fly {
    position: fixed;
    top: 10%;
    left: -250px;
    font-size: 2.6rem;
    pointer-events: none;
    z-index: 2;
    animation: flySanta 22s linear infinite;
    filter: drop-shadow(0 4px 10px rgba(0,0,0,0.4));
}
@keyframes flySanta {
    0% { left: -260px; transform: translateY(0px) rotate(-4deg); }
    50% { transform: translateY(-25px) rotate(3deg); }
    100% { left: 110vw; transform: translateY(10px) rotate(-4deg); }
}

/* Festive Header — Emojis kept separate so they render in full color! */
.fun-title-wrap {
    text-align: center;
    font-size: 2.5rem;
    font-weight: 900;
    animation: gentleBounce 2.5s ease-in-out infinite;
    margin-bottom: 0.15rem;
    line-height: 1.25;
}
.fun-title-text {
    background: linear-gradient(90deg, #b30000, #165b33, #c89200, #b30000);
    background-size: 200% auto;
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    animation: shineTitle 4s linear infinite;
}
@keyframes shineTitle { to { background-position: 200% center; } }
@keyframes gentleBounce {
    0%, 100% { transform: translateY(0); }
    50% { transform: translateY(-5px); }
}
.fun-subtitle {
    text-align: center; font-size: 1.05rem; font-weight: 800;
    color: #165b33 !important; letter-spacing: 1.2px; margin-bottom: 1rem;
}

/* JUMPING QUESTION CARD */
.question-jump-card {
    background: linear-gradient(135deg, #fffdf9 0%, #fff3d6 100%) !important;
    border: 3px solid #bb2528;
    border-radius: 22px;
    padding: 24px 28px;
    box-shadow: 0 12px 30px rgba(187, 37, 40, 0.18);
    animation: jumpPopIn 0.75s cubic-bezier(0.34, 1.56, 0.64, 1) both;
    margin-bottom: 16px;
}
@keyframes jumpPopIn {
    0% { opacity: 0; transform: scale(0.55) translateY(55px) rotate(-2deg); }
    60% { opacity: 1; transform: scale(1.06) translateY(-12px) rotate(1deg); }
    80% { transform: scale(0.98) translateY(4px) rotate(0deg); }
    100% { opacity: 1; transform: scale(1) translateY(0) rotate(0deg); }
}
.q-badge {
    display: inline-block;
    background: linear-gradient(90deg, #bb2528, #e74c3c);
    color: #ffffff !important; font-weight: 800; font-size: 0.95rem;
    padding: 5px 16px; border-radius: 50px; margin-bottom: 10px;
}
.q-en {
    font-size: 1.85rem; font-weight: 900; color: #1e272e !important; line-height: 1.25; margin-bottom: 8px;
}
.q-si {
    font-size: 1.4rem; font-weight: 700; color: #165b33 !important; line-height: 1.35;
}

/* QUESTION ANIMATION STAGE */
.q-anim-stage {
    display: flex; justify-content: center; align-items: center;
    gap: 22px; padding: 16px 12px; margin: 10px 0 14px 0;
    background: linear-gradient(90deg, rgba(22,91,51,0.10), rgba(248,178,41,0.22), rgba(187,37,40,0.10));
    border-radius: 18px; overflow: hidden;
}
.q-icon { font-size: 2.7rem; display: inline-block; }
.snackBounce { animation: snackBounceKF 1.1s ease-in-out infinite; }
@keyframes snackBounceKF {
    0%, 100% { transform: translateY(0) scale(1); }
    50% { transform: translateY(-16px) scale(1.18); }
}
.zoomAcross { animation: zoomAcrossKF 1.4s ease-in-out infinite; }
@keyframes zoomAcrossKF {
    0%, 100% { transform: translateX(-14px) skewX(-8deg); }
    50% { transform: translateX(18px) skewX(8deg) scale(1.15); }
}
.wiggleFloat { animation: wiggleFloatKF 1.6s ease-in-out infinite; }
@keyframes wiggleFloatKF {
    0%, 100% { transform: rotate(-10deg) translateY(0); }
    50% { transform: rotate(10deg) translateY(-10px); }
}
.spinWobble { animation: spinWobbleKF 2.2s ease-in-out infinite; }
@keyframes spinWobbleKF {
    0% { transform: rotate(0deg) scale(1); }
    50% { transform: rotate(180deg) scale(1.2); }
    100% { transform: rotate(360deg) scale(1); }
}
.heartBeat { animation: heartBeatKF 1s ease-in-out infinite; }
@keyframes heartBeatKF {
    0%, 100% { transform: scale(1); }
    35% { transform: scale(1.32); }
    65% { transform: scale(1.12); }
}
.waveSway { animation: waveSwayKF 2s ease-in-out infinite; }
@keyframes waveSwayKF {
    0%, 100% { transform: translateX(-10px) rotate(-6deg); }
    50% { transform: translateX(10px) rotate(6deg); }
}
.crownGlow { animation: crownGlowKF 1.3s ease-in-out infinite; filter: drop-shadow(0 0 10px #f8b229); }
@keyframes crownGlowKF {
    0%, 100% { transform: translateY(0) scale(1); }
    50% { transform: translateY(-12px) scale(1.25); }
}
.cheersClink { animation: cheersClinkKF 1.1s ease-in-out infinite; }
@keyframes cheersClinkKF {
    0%, 100% { transform: rotate(-15deg); }
    50% { transform: rotate(15deg) scale(1.22); }
}
.danceGroove { animation: danceGrooveKF 0.9s ease-in-out infinite; }
@keyframes danceGrooveKF {
    0%, 100% { transform: translateY(0) rotate(-14deg) scale(1); }
    50% { transform: translateY(-14px) rotate(14deg) scale(1.2); }
}

/* Timer, Winner Banner, Bars & Pills */
.timer-box {
    text-align: center; font-size: 2.1rem; font-weight: 900;
    padding: 12px 24px; border-radius: 16px; color: #ffffff !important;
    margin: 10px 0 18px 0; box-shadow: 0 6px 20px rgba(0,0,0,0.22);
    border: 2px solid rgba(255,255,255,0.7);
}
.winner-card {
    background: linear-gradient(135deg, #bb2528 0%, #e74c3c 30%, #f8b229 65%, #165b33 100%);
    background-size: 200% 200%;
    padding: 34px 22px; border-radius: 24px; text-align: center; color: #ffffff !important;
    border: 4px solid #fff3c4;
    box-shadow: 0 15px 40px rgba(187, 37, 40, 0.5);
    margin: 14px 0 22px 0;
    animation: jumpPopIn 0.8s cubic-bezier(0.34, 1.56, 0.64, 1) both, winnerPulse 1.8s ease-in-out infinite;
}
@keyframes winnerPulse {
    0%, 100% { transform: scale(1); }
    50% { transform: scale(1.03); }
}
.winner-title { font-size: 1.2rem; font-weight: 900; letter-spacing: 1.5px; text-transform: uppercase; color: #ffffff !important; text-shadow: 0 2px 6px rgba(0,0,0,0.35); }
.winner-name { font-size: 2.9rem; font-weight: 900; margin: 8px 0; color: #ffffff !important; text-shadow: 0 4px 12px rgba(0,0,0,0.4); line-height: 1.2; }
.winner-stats {
    font-size: 1.15rem; font-weight: 800; margin-top: 8px; color: #165b33 !important;
    background: rgba(255, 255, 255, 0.95); display: inline-block;
    padding: 6px 20px; border-radius: 50px;
}
.vote-row { margin-bottom: 12px; }
.vote-label {
    font-size: 1.1rem; font-weight: 800; margin-bottom: 4px;
    display: flex; justify-content: space-between; color: #1e272e !important;
}
.vote-label span { color: #1e272e !important; }
.bar-bg { background-color: #e2dcd3 !important; border-radius: 14px; height: 28px; width: 100%; overflow: hidden; }
.bar-fill { height: 100%; border-radius: 14px; transition: width 0.4s ease-in-out; }
.player-pill {
    display: inline-block;
    background: linear-gradient(135deg, #165b33, #1e824c) !important;
    color: #ffffff !important; font-weight: 800; padding: 8px 18px;
    border: 2px solid #f8b229;
    border-radius: 50px; margin: 5px; font-size: 1.05rem;
    box-shadow: 0 4px 10px rgba(22, 91, 51, 0.3);
    animation: jumpPopIn 0.5s ease both;
}
.summary-card {
    padding: 18px 22px; border-radius: 18px; margin-bottom: 14px;
    color: #ffffff !important; border: 2px solid rgba(248, 178, 41, 0.9);
    box-shadow: 0 8px 20px rgba(0,0,0,0.22);
    animation: jumpPopIn 0.6s ease both;
}
.summary-card div { color: #ffffff !important; }

.section-heading {
    font-size: 1.45rem;
    font-weight: 900;
    color: #8b0000 !important;
    margin: 6px 0 10px 0;
    display: flex;
    align-items: center;
    gap: 8px;
}
/* ---------- Additions for 40+ players ---------- */
.block-container [data-testid="stButton"] button,
.block-container .stButton button,
.block-container [data-testid="stFormSubmitButton"] button {
    width: 100% !important;
}
.pill-wrap {
    display: flex; flex-wrap: wrap; gap: 2px;
    max-height: 460px; overflow-y: auto;
    padding: 4px; border-radius: 14px;
}
.player-pill.compact {
    padding: 5px 13px; font-size: 0.95rem; margin: 3px; animation: none;
}
.player-pill.me {
    background: linear-gradient(135deg, #bb2528, #e74c3c) !important;
}
.votes-progress {
    background-color: #e2dcd3; border-radius: 12px; height: 16px; overflow: hidden; margin: -4px 0 14px 0;
}
.votes-progress > div {
    height: 100%; background: linear-gradient(90deg, #165b33, #2ecc71); transition: width 0.4s ease-in-out;
}
</style>
<!-- Twinkling Christmas String Lights -->
<div class="lights-strand">
    <div class="bulb red"></div><div class="bulb gold"></div><div class="bulb green"></div><div class="bulb blue"></div>
    <div class="bulb red"></div><div class="bulb gold"></div><div class="bulb green"></div><div class="bulb blue"></div>
    <div class="bulb red"></div><div class="bulb gold"></div><div class="bulb green"></div><div class="bulb blue"></div>
    <div class="bulb red"></div><div class="bulb gold"></div><div class="bulb green"></div><div class="bulb blue"></div>
    <div class="bulb red"></div><div class="bulb gold"></div><div class="bulb green"></div><div class="bulb blue"></div>
</div>

<!-- Flying Santa Sleigh + Continuous Snowfall -->
<div class="santa-fly">🦌🦌🛷🎅🎁✨</div>
<div class="snow-bg">
    <div class="flake" style="left: 3%; animation-duration: 8s; animation-delay: 0s; font-size: 1.8rem;">❄️</div>
    <div class="flake" style="left: 9%; animation-duration: 12s; animation-delay: 1.5s; font-size: 1.2rem;">❅</div>
    <div class="flake" style="left: 16%; animation-duration: 10s; animation-delay: 3s; font-size: 1.7rem;">🎄</div>
    <div class="flake" style="left: 23%; animation-duration: 9s; animation-delay: 0.5s; font-size: 1.5rem;">❄️</div>
    <div class="flake" style="left: 31%; animation-duration: 13s; animation-delay: 2s; font-size: 1.9rem;">⭐</div>
    <div class="flake" style="left: 39%; animation-duration: 8.5s; animation-delay: 4s; font-size: 1.4rem;">❄️</div>
    <div class="flake" style="left: 47%; animation-duration: 11s; animation-delay: 1s; font-size: 2.1rem;">❄️</div>
    <div class="flake" style="left: 55%; animation-duration: 12.5s; animation-delay: 2.8s; font-size: 1.7rem;">🎁</div>
    <div class="flake" style="left: 63%; animation-duration: 9.5s; animation-delay: 0.3s; font-size: 1.5rem;">❄️</div>
    <div class="flake" style="left: 71%; animation-duration: 14s; animation-delay: 1.8s; font-size: 1.8rem;">☃️</div>
    <div class="flake" style="left: 79%; animation-duration: 10.5s; animation-delay: 3.5s; font-size: 1.9rem;">❄️</div>
    <div class="flake" style="left: 87%; animation-duration: 11.5s; animation-delay: 0.9s; font-size: 1.6rem;">🔔</div>
    <div class="flake" style="left: 94%; animation-duration: 9s; animation-delay: 2.2s; font-size: 1.8rem;">❄️</div>
</div>
""", unsafe_allow_html=True)

# =====================================================================
# SHARED LIVE GAME STATE (one copy for every session, protected by a lock)
# =====================================================================
def _fresh_state(round_no: int = 1, players=None) -> dict:
    return {
        "players": dict(players or {}),   # player_id -> display name (insertion ordered)
        "current_q_index": 0,
        "phase": "lobby",                 # lobby | voting | winner | summary
        "q_start_time": None,
        "votes": {},                      # q_index -> {voter_id: candidate_name}
        "round": round_no,                # bumps on reset so widget keys never clash
    }


@st.cache_resource
def get_store():
    return {"lock": threading.RLock(), "state": _fresh_state()}


STORE = get_store()
LOCK = STORE["lock"]
STATE = STORE["state"]


def remaining_seconds(q_start_time) -> int:
    if q_start_time is None:
        return QUESTION_DURATION
    elapsed = time.time() - q_start_time
    return max(0, math.ceil(QUESTION_DURATION - elapsed))


def snapshot() -> dict:
    """Consistent read-only copy of the shared state, taken under the lock."""
    with LOCK:
        return {
            "players": dict(STATE["players"]),
            "current_q_index": STATE["current_q_index"],
            "phase": STATE["phase"],
            "q_start_time": STATE["q_start_time"],
            "votes": {q: dict(v) for q, v in STATE["votes"].items()},
            "round": STATE["round"],
        }


def _active_vote_count(q_idx: int) -> int:
    """Votes cast for q_idx by people who are still in the game. Call under LOCK."""
    votes = STATE["votes"].get(q_idx, {})
    return sum(1 for voter in votes if voter in STATE["players"])


def advance_if_needed():
    """Move voting -> winner when time is up or everyone has voted.
    Runs from every session, so the game never stalls if the projector tab drops."""
    with LOCK:
        if STATE["phase"] != "voting":
            return
        q_idx = STATE["current_q_index"]
        n_players = len(STATE["players"])
        time_up = remaining_seconds(STATE["q_start_time"]) <= 0
        all_voted = n_players > 0 and _active_vote_count(q_idx) >= n_players
        if time_up or all_voted:
            STATE["phase"] = "winner"


def clean_name(raw: str) -> str:
    name = " ".join((raw or "").split())  # collapse spaces/tabs/newlines
    name = name[:MAX_NAME_LEN].strip()
    return name.title()


def join_player(raw_name: str):
    """Returns (player_id, None) on success or (None, error_message)."""
    name = clean_name(raw_name)
    if not name:
        return None, "⚠️ Please enter your name."
    with LOCK:
        phase = STATE["phase"]
        if phase == "summary":
            return None, "🎅 The game has finished — check the projector for the winners!"
        if phase != "lobby" and not ALLOW_LATE_JOIN:
            return None, "⚠️ Game is already in progress! Check the projector screen."
        if len(STATE["players"]) >= MAX_PLAYERS:
            return None, f"⚠️ The game is full ({MAX_PLAYERS} players)."
        taken = {n.casefold() for n in STATE["players"].values()}
        if name.casefold() in taken:
            return None, (
                f"⚠️ <b>{html.escape(name)}</b> has already joined. If that's someone else, add your "
                "surname or an initial (e.g. <i>Nimal P</i>). If it's you on a new phone or tab, "
                "ask the host to remove the old entry, then join again."
            )
        pid = uuid.uuid4().hex[:12]
        STATE["players"][pid] = name
        return pid, None


def remove_players_by_id(pids):
    with LOCK:
        for pid in pids:
            STATE["players"].pop(pid, None)
            for q_votes in STATE["votes"].values():
                q_votes.pop(pid, None)


def cast_vote(pid: str, q_idx: int, candidate: str):
    """All checks happen under the lock, so late clicks or double taps can't sneak in."""
    with LOCK:
        if STATE["phase"] != "voting" or STATE["current_q_index"] != q_idx:
            return False, "⏰ Voting for this question has closed."
        if remaining_seconds(STATE["q_start_time"]) <= 0:
            return False, "⏰ Time's up!"
        if pid not in STATE["players"]:
            return False, "⚠️ You're no longer in the game. Please join again."
        if candidate not in STATE["players"].values():
            return False, "⚠️ That teammate is no longer in the game."
        if not ALLOW_SELF_VOTE and STATE["players"][pid] == candidate:
            return False, "😄 Nice try — you can't vote for yourself!"
        q_votes = STATE["votes"].setdefault(q_idx, {})
        if pid in q_votes:
            return False, f"✅ You already voted for <b>{html.escape(q_votes[pid])}</b>."
        q_votes[pid] = candidate
    advance_if_needed()
    return True, None


# ---------- Host actions (every one checks the phase it expects, so a double click is harmless) ----------
def host_start_game():
    with LOCK:
        if STATE["phase"] == "lobby" and len(STATE["players"]) >= MIN_PLAYERS_TO_START:
            STATE["current_q_index"] = 0
            STATE["votes"] = {}
            STATE["phase"] = "voting"
            STATE["q_start_time"] = time.time()


def host_reveal_now(expected_q: int):
    with LOCK:
        if STATE["phase"] == "voting" and STATE["current_q_index"] == expected_q:
            STATE["phase"] = "winner"


def host_next_question(expected_q: int):
    with LOCK:
        if (STATE["phase"] == "winner" and STATE["current_q_index"] == expected_q
                and expected_q < TOTAL_Q - 1):
            STATE["current_q_index"] = expected_q + 1
            STATE["phase"] = "voting"
            STATE["q_start_time"] = time.time()


def host_show_summary(expected_q: int):
    with LOCK:
        if STATE["phase"] == "winner" and STATE["current_q_index"] == expected_q:
            STATE["phase"] = "summary"


def host_reset_keep_players():
    with LOCK:
        new_state = _fresh_state(STATE["round"] + 1, STATE["players"])
        STATE.clear()
        STATE.update(new_state)


def host_clear_everything():
    with LOCK:
        new_state = _fresh_state(STATE["round"] + 1)
        STATE.clear()
        STATE.update(new_state)


def host_remove_selected():
    """on_click callback for the lobby 'Remove' button."""
    names = st.session_state.get("remove_sel", []) or []
    with LOCK:
        pids = [pid for pid, n in STATE["players"].items() if n in names]
    remove_players_by_id(pids)
    st.session_state["remove_sel"] = []


# =====================================================================
# RENDER HELPERS
# =====================================================================
def esc(text) -> str:
    return html.escape(str(text))


def notice_box(text: str, kind: str = "info"):
    """Dark-mode-proof high-contrast status banner. `text` may contain trusted HTML."""
    st.markdown(f'<div class="xmas-notice xmas-notice-{kind}">{text}</div>', unsafe_allow_html=True)


def get_top_winners(vote_list):
    """Returns (list_of_tied_first_place_names, top_vote_count, total_votes)."""
    if not vote_list:
        return [], 0, 0
    counts = Counter(vote_list)
    top_count = max(counts.values())
    winners = [name for name, c in counts.items() if c == top_count]
    return winners, top_count, len(vote_list)


@st.cache_data(show_spinner=False)
def make_qr(url: str) -> bytes:
    img = qrcode.make(url)
    buf = BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def render_christmas_bgm(enabled: bool):
    if not enabled:
        return
    st.audio(AUDIO["bgm_bytes"], format="audio/wav", loop=True, autoplay=True)


def render_fanfare(q_idx: int, round_no: int):
    # Same markup on every refresh -> the browser keeps the element and doesn't replay it.
    st.markdown(f"""
    <!-- fanfare_{round_no}_{q_idx} -->
    <audio autoplay style="display:none;">
        <source src="data:audio/wav;base64,{AUDIO['fanfare_b64']}" type="audio/wav">
    </audio>
    """, unsafe_allow_html=True)


def render_timer(remaining: int):
    if remaining > 15:
        bg = "linear-gradient(90deg, #165b33, #2ecc71)"
    elif remaining > 7:
        bg = "linear-gradient(90deg, #d4a017, #f8b229)"
    else:
        bg = "linear-gradient(90deg, #8b0000, #ff3b3b)"
    st.markdown(f'<div class="timer-box" style="background: {bg};">⏳ {remaining}s remaining</div>',
                unsafe_allow_html=True)


def render_question_card(q_idx: int, phase: str, include_stage=True):
    q = QUESTIONS_DATA[q_idx]
    icons_html = "".join(
        f'<span class="q-icon {q["anim"]}" style="animation-delay: {i * 0.15}s;">{ic}</span>'
        for i, ic in enumerate(q["icons"])
    )
    stage_html = f'<div class="q-anim-stage">{icons_html}</div>' if include_stage else ""
    st.markdown(f"""
    <!-- q_card_{q_idx}_{phase} -->
    <div class="question-jump-card">
        <div class="q-badge">🎄 Question {q_idx + 1} of {TOTAL_Q} • {q["badge"]}</div>
        <div class="q-en">{q_idx + 1}. {q["en"]}</div>
        <div class="q-si">{q["si"]}</div>
        {stage_html}
    </div>
    """, unsafe_allow_html=True)


def render_vote_progress(n_votes: int, n_players: int):
    pct = round(100 * n_votes / n_players) if n_players else 0
    st.markdown(
        f'<div class="section-heading">🎁 Votes In: {n_votes} / {n_players}</div>'
        f'<div class="votes-progress"><div style="width:{min(pct, 100)}%;"></div></div>',
        unsafe_allow_html=True,
    )


def render_top5_bars(vote_list, title="🎄 Live Top 5"):
    st.markdown(f'<div class="section-heading">{title}</div>', unsafe_allow_html=True)
    if not vote_list:
        notice_box("🎅 Waiting for votes to come in...", "info")
        return

    counts = Counter(vote_list)
    top_count = max(counts.values())
    total = len(vote_list)
    bar_colors = [
        "linear-gradient(90deg, #bb2528, #ff4d4d)",
        "linear-gradient(90deg, #165b33, #2ecc71)",
        "linear-gradient(90deg, #d4a017, #f8b229)",
        "linear-gradient(90deg, #8b0000, #e74c3c)",
        "linear-gradient(90deg, #146b3a, #27ae60)",
    ]
    medals = ["🥇", "🥈", "🥉", "4️⃣", "5️⃣"]
    rows = []
    for i, (name, count) in enumerate(counts.most_common(5)):
        pct = round(count / total * 100)
        is_top = count == top_count
        color = bar_colors[0] if is_top else bar_colors[i % len(bar_colors)]
        medal = "🥇" if is_top else medals[i]
        rows.append(f"""
        <div class="vote-row">
            <div class="vote-label">
                <span>{medal} {esc(name)}</span>
                <span>{count} vote(s) — {pct}%</span>
            </div>
            <div class="bar-bg">
                <div class="bar-fill" style="width: {pct}%; background: {color};"></div>
            </div>
        </div>""")
    st.markdown("".join(rows), unsafe_allow_html=True)


def render_winner_banner(vote_list, q_idx: int):
    if not vote_list:
        notice_box("⚠️ No votes were cast for this question.", "warn")
        return
    q = QUESTIONS_DATA[q_idx]
    winners, top_count, total = get_top_winners(vote_list)
    winners_display = " & ".join(esc(w) for w in winners)
    title_label = "TIE — JOINT WINNERS!" if len(winners) > 1 else "WINNER!"
    pct = round(top_count / total * 100)
    each_text = " each" if len(winners) > 1 else ""
    st.markdown(f"""
    <!-- winner_{q_idx} -->
    <div class="winner-card">
        <div class="winner-title">🎄 {q["badge"]} — {title_label} 🎄</div>
        <div class="winner-name">🏆 {winners_display} 🏆</div>
        <div class="winner-stats">{top_count} out of {total} votes{each_text} ({pct}%)</div>
    </div>
    """, unsafe_allow_html=True)


def render_player_pills(names, highlight=None):
    if not names:
        return
    pills = "".join(
        f'<span class="player-pill compact{" me" if n == highlight else ""}">🎄 {esc(n)}</span>'
        for n in names
    )
    st.markdown(f'<div class="pill-wrap">{pills}</div>', unsafe_allow_html=True)


def render_summary(snap: dict, n_cols: int):
    summary_gradients = [
        "linear-gradient(135deg, #bb2528, #8b0000)",
        "linear-gradient(135deg, #165b33, #0b3d2e)",
        "linear-gradient(135deg, #c79100, #8c6200)",
    ]
    cols = st.columns(n_cols, gap="medium")
    for i, q in enumerate(QUESTIONS_DATA):
        q_votes = list(snap["votes"].get(i, {}).values())
        bg = summary_gradients[i % len(summary_gradients)]
        if q_votes:
            winners, top_count, total = get_top_winners(q_votes)
            winner_text = f"🥇 {' & '.join(esc(w) for w in winners)} ({top_count}/{total})"
        else:
            winner_text = "No votes"
        cols[i % n_cols].markdown(f"""
        <div class="summary-card" style="background: {bg}; animation-delay: {i * 0.06}s;">
            <div style="font-size: 0.9rem; opacity: 0.95; font-weight:700;">Q{i + 1} {q['icons'][0]} {q['en']}</div>
            <div style="font-size: 1.45rem; font-weight: 900; margin-top: 6px;">{winner_text}</div>
        </div>
        """, unsafe_allow_html=True)


# =====================================================================
# PLAYER IDENTITY (survives a phone refresh via ?pid=... in the URL)
# =====================================================================
def sync_player_identity():
    with LOCK:
        players = dict(STATE["players"])
    pid = st.session_state.get("pid")
    if pid and pid not in players:          # host removed this player
        st.session_state["pid"] = None
        pid = None
    url_pid = st.query_params.get("pid")
    if pid:
        if url_pid != pid:
            st.query_params["pid"] = pid
    elif url_pid:
        if url_pid in players:              # page was refreshed -> restore identity
            st.session_state["pid"] = url_pid
        else:
            del st.query_params["pid"]


# =====================================================================
# SIDEBAR: HOST LOGIN & SOUND CONTROLS
# =====================================================================
st.sidebar.title("🎄 CSSD Christmas Party")
mode = st.sidebar.radio("Select View", ["🎮 Player (Phone)", "🔒 Host (Projector)"])

is_host = False
if mode == "🔒 Host (Projector)":
    if st.session_state.get("host_unlocked"):
        is_host = True
        if st.sidebar.button("Log Out Host"):
            st.session_state["host_unlocked"] = False
            st.rerun()
    else:
        st.sidebar.info("Enter Host PIN to unlock projector view.")
        pin = st.sidebar.text_input("Host PIN", type="password")
        if st.sidebar.button("Unlock Host Mode"):
            if hmac.compare_digest(pin.encode(), HOST_PIN.encode()):
                st.session_state["host_unlocked"] = True
                st.rerun()
            else:
                st.sidebar.error("Incorrect PIN!")

st.sidebar.divider()
sound_on = st.sidebar.toggle("🎵 Christmas Music (Jingle Bells)", value=is_host)

if is_host:
    with st.sidebar.expander("🛠️ Emergency controls"):
        st.caption("Use these only if something goes wrong during the party.")
        st.button("↩️ Back to lobby (keep players & clear votes)", on_click=host_reset_keep_players)
        confirm_clear = st.checkbox("I really want to remove everyone")
        st.button("🧹 Remove ALL players & votes", on_click=host_clear_everything,
                  disabled=not confirm_clear)


# =====================================================================
# PLAYER PHONE FRAGMENT
# =====================================================================
def _on_join_submit():
    pid, err = join_player(st.session_state.get("join_name", ""))
    if pid:
        st.session_state["pid"] = pid
        st.session_state["join_error"] = None
    else:
        st.session_state["join_error"] = err


def _on_vote_submit(pid: str, q_idx: int, select_key: str):
    choice = st.session_state.get(select_key)
    if not choice:
        st.session_state["vote_error"] = "⚠️ Pick a teammate first."
        return
    ok, err = cast_vote(pid, q_idx, choice)
    st.session_state["vote_error"] = None if ok else err


@st.fragment(run_every=PLAYER_REFRESH_SEC)
def live_player_area():
    advance_if_needed()
    snap = snapshot()
    players = snap["players"]
    phase = snap["phase"]
    q_idx = snap["current_q_index"]

    pid = st.session_state.get("pid")
    if pid and pid not in players:
        # Removed by the host: forget identity, then a full rerun clears ?pid= from the URL.
        st.session_state["pid"] = None
        st.session_state["join_error"] = "⚠️ The host removed your name. Please join again."
        st.rerun()
    if pid and st.query_params.get("pid") != pid and st.session_state.get("url_synced") != pid:
        st.session_state["url_synced"] = pid   # guard: only ever one full rerun per join
        st.rerun()

    # ---------- Not joined yet ----------
    if not pid:
        if phase == "summary":
            notice_box(f"🎅 Ho Ho Ho! All {TOTAL_Q} awards are complete! Here are the winners:", "success")
            render_summary(snap, n_cols=1)
            return
        if phase != "lobby" and not ALLOW_LATE_JOIN:
            notice_box("⚠️ Game is already in progress! Check the projector screen.", "warn")
            return

        heading = ("🎅 Enter your name to join the Christmas Party!" if phase == "lobby"
                   else "🎅 The game has started — join now and vote from this question!")
        st.markdown(f'<div class="section-heading">{heading}</div>', unsafe_allow_html=True)
        with st.form("join_form", clear_on_submit=True):
            st.text_input("Your Name (e.g., Nisala, Srinath, Rumesh):",
                          key="join_name", max_chars=MAX_NAME_LEN)
            st.form_submit_button("Join Party Game 🎁", on_click=_on_join_submit)
        if st.session_state.get("join_error"):
            notice_box(st.session_state["join_error"], "warn")

        if phase == "lobby":
            st.divider()
            st.markdown(f'<div class="section-heading">🎄 Joined Teammates ({len(players)})</div>',
                        unsafe_allow_html=True)
            if players:
                render_player_pills(list(players.values()))
            else:
                notice_box("🎅 Waiting for players to join...", "info")
        return

    my_name = players[pid]

    # ---------- Lobby ----------
    if phase == "lobby":
        notice_box(f"🎄 Merry Christmas <b>{esc(my_name)}</b>! Look at the projector — game starts soon!",
                   "success")
        st.divider()
        st.markdown(f'<div class="section-heading">🎄 Joined Teammates ({len(players)})</div>',
                    unsafe_allow_html=True)
        render_player_pills(list(players.values()), highlight=my_name)

    # ---------- Voting ----------
    elif phase == "voting":
        remaining = remaining_seconds(snap["q_start_time"])
        q_votes = snap["votes"].get(q_idx, {})
        my_vote = q_votes.get(pid)

        render_question_card(q_idx, phase, include_stage=True)
        render_timer(remaining)

        if my_vote or remaining == 0:
            if my_vote:
                notice_box(f"✅ You voted for <b>{esc(my_vote)}</b>!", "success")
            else:
                notice_box("⏰ Time's up!", "error")
            n_active = sum(1 for v in q_votes if v in players)
            render_vote_progress(n_active, len(players))
            render_top5_bars(list(q_votes.values()), title="🎄 Present Voting — Top 5")
        else:
            options = [n for p, n in players.items() if ALLOW_SELF_VOTE or p != pid]
            options.sort(key=str.casefold)   # alphabetical = easy to find among 40+ names
            select_key = f"vote_sel_{snap['round']}_{q_idx}"
            st.markdown(
                f"<p style='font-weight:800; color:#1e272e !important;'>Playing as <b>{esc(my_name)}</b> — "
                f"pick a teammate (tap the box and type to search {len(options)} names):</p>",
                unsafe_allow_html=True,
            )
            choice = st.selectbox(
                "Your vote",
                options,
                index=None,
                placeholder="🔍 Tap here & type a name…",
                key=select_key,
                label_visibility="collapsed",
            )
            st.button(
                f"🎁 Vote for {choice}" if choice else "🎁 Choose a name above",
                type="primary",
                key=f"vote_btn_{snap['round']}_{q_idx}",
                disabled=choice is None,
                on_click=_on_vote_submit,
                args=(pid, q_idx, select_key),
            )
            if st.session_state.get("vote_error"):
                notice_box(st.session_state["vote_error"], "warn")
                st.session_state["vote_error"] = None

    # ---------- Winner ----------
    elif phase == "winner":
        q_votes = list(snap["votes"].get(q_idx, {}).values())
        render_question_card(q_idx, phase, include_stage=False)
        render_winner_banner(q_votes, q_idx)
        render_top5_bars(q_votes, title="📊 Top 5 Results")

    # ---------- Summary ----------
    elif phase == "summary":
        notice_box(f"🎅 Ho Ho Ho! All {TOTAL_Q} awards are complete! Here are the Grand Winners:", "success")
        render_summary(snap, n_cols=1)


# =====================================================================
# HOST PROJECTOR FRAGMENT (LANDSCAPE)
# =====================================================================
@st.fragment(run_every=HOST_REFRESH_SEC)
def live_host_area():
    advance_if_needed()
    snap = snapshot()
    players = snap["players"]
    phase = snap["phase"]
    q_idx = snap["current_q_index"]

    snow_token = f"{snap['round']}_{phase}_{q_idx}"
    if st.session_state.get("last_snow_token") != snow_token and phase in ("voting", "winner", "summary"):
        st.session_state["last_snow_token"] = snow_token
        st.snow()

    # ---------- LOBBY ----------
    if phase == "lobby":
        left, right = st.columns([1, 1.6], gap="large")
        with left:
            st.markdown('<div class="section-heading">📱 Scan QR to Join the Party!</div>', unsafe_allow_html=True)
            app_url = st.text_input("Game URL:", value=DEFAULT_APP_URL, key="app_url")
            st.image(make_qr(app_url.strip() or DEFAULT_APP_URL), width=290)
            st.caption("Open phone camera → Scan QR → Enter your name!")

        with right:
            st.markdown(f'<div class="section-heading">🎅 Joined CSSD Players ({len(players)})</div>',
                        unsafe_allow_html=True)
            if not players:
                notice_box("🎄 Waiting for CSSD teammates to scan and join...", "info")
            else:
                render_player_pills(list(players.values()))
                with st.expander(f"🗑️ Remove duplicate / typo names ({len(players)} joined)"):
                    st.multiselect(
                        "Select names to remove",
                        sorted(players.values(), key=str.casefold),
                        key="remove_sel",
                        placeholder="Type to search names…",
                    )
                    st.button("Remove selected", on_click=host_remove_selected,
                              disabled=not st.session_state.get("remove_sel"))

            st.divider()
            can_start = len(players) >= MIN_PLAYERS_TO_START
            st.button(
                f"🚀 Start CSSD Christmas Party Game! ({len(players)} players)",
                type="primary",
                disabled=not can_start,
                on_click=host_start_game,
                key=f"start_{snap['round']}",
            )
            if not can_start:
                st.caption(f"Need at least {MIN_PLAYERS_TO_START} joined players to start.")

    # ---------- VOTING ----------
    elif phase == "voting":
        remaining = remaining_seconds(snap["q_start_time"])
        q_votes = snap["votes"].get(q_idx, {})
        n_active = sum(1 for v in q_votes if v in players)

        left, right = st.columns([1.25, 1], gap="large")
        with left:
            render_question_card(q_idx, phase, include_stage=True)
            render_timer(remaining)
            render_vote_progress(n_active, len(players))
            st.button(
                "⏹️ End Timer & Reveal Winner Now",
                type="primary",
                on_click=host_reveal_now,
                args=(q_idx,),
                key=f"reveal_{snap['round']}_{q_idx}",
            )
        with right:
            render_top5_bars(list(q_votes.values()), title="🎄 Live Top 5 Race")

    # ---------- WINNER ----------
    elif phase == "winner":
        vote_list = list(snap["votes"].get(q_idx, {}).values())
        render_fanfare(q_idx, snap["round"])

        left, right = st.columns([1.25, 1], gap="large")
        with left:
            render_question_card(q_idx, phase, include_stage=True)
            render_winner_banner(vote_list, q_idx)
        with right:
            render_top5_bars(vote_list, title="📊 Final Top 5 Breakdown")
            st.divider()
            if q_idx < TOTAL_Q - 1:
                st.button(
                    f"▶️ Jump to Question {q_idx + 2} ({QUESTION_DURATION}s Timer) 🎄",
                    type="primary",
                    on_click=host_next_question,
                    args=(q_idx,),
                    key=f"next_{snap['round']}_{q_idx}",
                )
            else:
                st.button(
                    f"🏆 Reveal All {TOTAL_Q} CSSD Christmas Winners!",
                    type="primary",
                    on_click=host_show_summary,
                    args=(q_idx,),
                    key=f"summary_{snap['round']}",
                )

    # ---------- FINAL SUMMARY ----------
    elif phase == "summary":
        st.markdown("<h2 style='text-align:center; color:#8b0000 !important;'>"
                    "🎄 CSSD 2026 Christmas Hall of Fame 🎅</h2>", unsafe_allow_html=True)
        render_summary(snap, n_cols=3)
        st.divider()
        st.button("🔄 Reset & Play Again (Keep Joined Players)", on_click=host_reset_keep_players,
                  key=f"reset_{snap['round']}")


# =====================================================================
# MAIN ROUTER
# =====================================================================
if not is_host:
    st.markdown("""
    <style>
    .block-container { max-width: 680px !important; padding: 1.5rem 1.3rem !important; }
    </style>
    """, unsafe_allow_html=True)

    st.markdown('<div class="fun-title-wrap">🎄 <span class="fun-title-text">CSSD Christmas Party 2026</span> 🎅</div>',
                unsafe_allow_html=True)
    st.markdown('<div class="fun-subtitle">✨ Vote, Laugh & Celebrate Together ✨</div>', unsafe_allow_html=True)
    render_christmas_bgm(sound_on)

    if mode == "🔒 Host (Projector)":
        notice_box("🔒 Projector Host view is locked. Open the top-left sidebar (<b>&gt;</b>) and enter the Host PIN.",
                   "warn")
        st.stop()

    sync_player_identity()
    live_player_area()
else:
    st.markdown("""
    <style>
    .block-container { max-width: 96% !important; padding: 1.6rem 2.6rem !important; }
    </style>
    """, unsafe_allow_html=True)

    st.markdown('<div class="fun-title-wrap">🎄 <span class="fun-title-text">CSSD Christmas Party Game 2026</span> 🎅</div>',
                unsafe_allow_html=True)
    st.markdown('<div class="fun-subtitle">❄️ Merry Christmas CSSD Team! ❄️</div>', unsafe_allow_html=True)
    render_christmas_bgm(sound_on)
    live_host_area()
