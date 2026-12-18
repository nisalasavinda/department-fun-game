import time
import math
import wave
import struct
import base64
import streamlit as st
import qrcode
from io import BytesIO
from collections import Counter

st.set_page_config(
    page_title="CSSD Christmas Party Game 2026",
    page_icon="🎄",
    layout="wide",
    initial_sidebar_state="collapsed"
)

# --- CONFIG ---
HOST_PIN = "1234"
QUESTION_DURATION = 30  # seconds
DEFAULT_APP_URL = "https://department-fun-game-hapsa34ctyncyneasdkdc8.streamlit.app"

# --- BUILT-IN CHRISTMAS MUSIC SYNTHESIZER ---
@st.cache_resource
def build_christmas_audio_b64():
    sample_rate = 22050
    notes_freq = {
        "C4": 261.63, "D4": 293.66, "E4": 329.63, "F4": 349.23, "F#4": 369.99,
        "G4": 392.00, "A4": 440.00, "B4": 493.88,
        "C5": 523.25, "D5": 587.33, "E5": 659.25, "F5": 698.46, "G5": 783.99,
        "REST": 0.0
    }

    jingle_melody = [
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

    winner_fanfare = [
        ("C5", 0.5), ("E5", 0.5), ("G5", 0.5), ("C5", 0.5),
        ("E5", 0.5), ("G5", 1.8), ("REST", 0.2)
    ]

    def synth_wav_b64(melody, beat_sec=0.23, volume=0.28):
        buf = BytesIO()
        with wave.open(buf, "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(sample_rate)
            frames = bytearray()
            for note, beats in melody:
                dur = beats * beat_sec
                n_samples = int(sample_rate * dur)
                freq = notes_freq.get(note, 0.0)
                for s in range(n_samples):
                    if freq == 0.0:
                        val = 0
                    else:
                        t = s / sample_rate
                        env = min(1.0, s / (0.008 * sample_rate)) * math.exp(-3.2 * t / max(dur, 0.15))
                        wave_val = (
                            0.68 * math.sin(2 * math.pi * freq * t)
                            + 0.22 * math.sin(2 * math.pi * (freq * 2) * t)
                            + 0.10 * math.sin(2 * math.pi * (freq * 3) * t)
                        )
                        val = int(32767 * volume * env * wave_val)
                    frames.extend(struct.pack("<h", max(-32767, min(32767, val))))
            wf.writeframes(bytes(frames))
        return base64.b64encode(buf.getvalue()).decode("ascii")

    return {
        "bgm": synth_wav_b64(jingle_melody, beat_sec=0.24, volume=0.25),
        "fanfare": synth_wav_b64(winner_fanfare, beat_sec=0.18, volume=0.35),
    }

AUDIO_DATA = build_christmas_audio_b64()

# --- QUESTIONS + MATCHING ANIMATIONS ---
QUESTIONS_DATA = [
    {
        "en": "Who always shows up the moment snacks arrive?",
        "si": "කෑම එකක් ගෙනාව ගමන් ඉවෙන් වගේ මුලින්ම එතැනට එන්නේ කවුද?",
        "icons": ["🍕", "🍔", "🍩", "🍗", "🍰"],
        "anim": "snackBounce",
        "badge": "🍕 Snack Radar Alert!"
    },
    {
        "en": "Who disappears the second office hours end?",
        "si": "ඔෆිස් ඉවර වෙන වෙලාවට හරියටම අතුරුදහන් වෙන්නේ කවුද?",
        "icons": ["🏃‍♂️", "💨", "🕟", "🚪", "⚡"],
        "anim": "zoomAcross",
        "badge": "🕟 4:45 PM Ninja!"
    },
    {
        "en": "Who looks the busiest while doing nothing?",
        "si": "මොකුත් නොකර ගොඩක් බිසී වගේ පෙන්නන්නේ කවුද?",
        "icons": ["💻", "🧐", "☕", "📊", "😴"],
        "anim": "wiggleFloat",
        "badge": "💻 Master of Pretending!"
    },
    {
        "en": "Who makes confident predictions that always turn out completely wrong?",
        "si": "ලොකු විශ්වාසයකින් අනාවැකි කියලා හැමදාම ඒකේ අනිත් පැත්ත වෙන්නේ කාටද?",
        "icons": ["🔮", "📉", "🤷‍♂️", "❌", "🎲"],
        "anim": "spinWobble",
        "badge": "🔮 Broken Crystal Ball!"
    },
    {
        "en": "Who always has an \"urgent family function\" on office trip days?",
        "si": "ඔෆිස් ට්‍රිප් එකක් දාපු ගමන් \"හදිසි ගෙදර වැඩක්\" වැටෙන්නේ කාටද?",
        "icons": ["🚌", "🎭", "🏠", "📵", "🙈"],
        "anim": "wiggleFloat",
        "badge": "🚌 Trip Escape Artist!"
    },
    {
        "en": "Who suddenly has free time the second a girl asks for help?",
        "si": "ගෑනු ළමයෙක් උදව්වක් ඉල්ලපු ගමන් හදිසියේම ෆ්‍රී වෙන්නේ කවුද?",
        "icons": ["🦸‍♂️", "💘", "✨", "🌹", "😍"],
        "anim": "heartBeat",
        "badge": "💘 Instant Superhero!"
    },
    {
        "en": "Which teammate would you want with you on a deserted island?",
        "si": "පාලු දූපතක තනි වුණොත් ඔයා ළඟින්ම තියාගන්න කැමති කාවද?",
        "icons": ["🏝️", "🌊", "🥥", "⛵", "🦀"],
        "anim": "waveSway",
        "badge": "🏝️ Island Survival Partner!"
    },
    {
        "en": "Whose smile or laugh can instantly fix a stressful day?",
        "si": "හිනාවෙන් හරි කතාවෙන් හරි ඔෆිස් එකේ ස්ට්‍රෙස් එක නැති කරන්නේ කවුද?",
        "icons": ["😂", "🌞", "💖", "🌈", "😊"],
        "anim": "heartBeat",
        "badge": "🌞 Stress Buster!"
    },
    {
        "en": "Who is always the first to drop everything and help a teammate?",
        "si": "තමන්ගේ වැඩේ පැත්තකින් තියලා හැමෝටම උදව් කරන්න දුවගෙන එන්නේ කවුද?",
        "icons": ["🤝", "🚀", "🌟", "🛟", "🙌"],
        "anim": "snackBounce",
        "badge": "🤝 Ultimate Team Player!"
    },
    {
        "en": "Who quietly handles the hardest tasks without complaining?",
        "si": "කිසිම කෙඳිරියක් නැතුව අමාරුම වැඩ ටික කරලා දෙන්නේ කවුද?",
        "icons": ["💪", "🛠️", "🏅", "🔥", "🦁"],
        "anim": "heartBeat",
        "badge": "💪 Silent Legend!"
    },
    {
        "en": "👑 CSSD King 2026 👑",
        "si": "2026 CSSD රජු කවුද?",
        "icons": ["👑", "🤴", "✨", "🏆", "🦁"],
        "anim": "crownGlow",
        "badge": "👑 Royal Award 2026"
    },
    {
        "en": "👑 CSSD Queen 2026 👑",
        "si": "2026 CSSD රැජින කවුද?",
        "icons": ["👑", "👸", "💎", "✨", "🌹"],
        "anim": "crownGlow",
        "badge": "💎 Royal Award 2026"
    },
    {
        "en": "🍻 CSSD Best Drinker of 2026 🍻",
        "si": "2026 CSSD හොඳම බීමත්ම සාමාජිකයා!",
        "icons": ["🍻", "🥂", "🍷", "🍹", "🎉"],
        "anim": "cheersClink",
        "badge": "🍻 Cheers Champion 2026"
    },
    {
        "en": "💃 CSSD Best Dancer of 2026 🕺",
        "si": "2026 CSSD හොඳම නර්තන ශිල්පියා!",
        "icons": ["💃", "🕺", "🪩", "🎶", "🔥"],
        "anim": "danceGroove",
        "badge": "🪩 Dance Floor Star 2026"
    },
    {
        "en": "🎤 CSSD Best Singer of 2026 🎶",
        "si": "2026 CSSD හොඳම ගායකයා හෝ ගායිකාව!",
        "icons": ["🎤", "🎶", "🎵", "🎸", "🌟"],
        "anim": "snackBounce",
        "badge": "🎤 Golden Voice 2026"
    },
]

# --- FESTIVE CHRISTMAS CSS (100% DARK/LIGHT MODE SAFE) ---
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

# --- SHARED LIVE GAME STATE ---
@st.cache_resource
def get_game_state():
    return {
        "players": [],
        "current_q_index": 0,
        "phase": "lobby",
        "q_start_time": None,
        "votes": {}
    }

state = get_game_state()

# --- HELPERS ---
def notice_box(text: str, kind: str = "info"):
    """Dark-mode-proof high-contrast status banner."""
    st.markdown(f'<div class="xmas-notice xmas-notice-{kind}">{text}</div>', unsafe_allow_html=True)

def get_top_winners(vote_list):
    """Returns (list_of_tied_first_place_names, top_vote_count, total_votes)."""
    if not vote_list:
        return [], 0, 0
    counts = Counter(vote_list)
    top_count = max(counts.values())
    winners = [name for name, c in counts.items() if c == top_count]
    return winners, top_count, len(vote_list)

def make_qr(url: str):
    qr = qrcode.make(url)
    buf = BytesIO()
    qr.save(buf, format="PNG")
    return buf.getvalue()

def render_christmas_bgm(enabled: bool):
    if not enabled:
        return
    st.markdown(f"""
    <div style="text-align:center; margin-bottom: 8px;">
        <audio id="xmas-bgm" autoplay loop controls style="height: 32px; border-radius: 20px; opacity: 0.9;">
            <source src="data:audio/wav;base64,{AUDIO_DATA['bgm']}" type="audio/wav">
        </audio>
    </div>
    """, unsafe_allow_html=True)

def play_winner_fanfare(q_idx: int):
    token = f"fanfare_played_{q_idx}"
    if st.session_state.get(token):
        return
    st.session_state[token] = True
    st.markdown(f"""
    <!-- fanfare_{q_idx} -->
    <audio autoplay style="display:none;">
        <source src="data:audio/wav;base64,{AUDIO_DATA['fanfare']}" type="audio/wav">
    </audio>
    """, unsafe_allow_html=True)

def get_remaining_seconds():
    if state["q_start_time"] is None:
        return QUESTION_DURATION
    elapsed = time.time() - state["q_start_time"]
    return max(0, int(QUESTION_DURATION - elapsed))

def render_timer(remaining):
    if remaining > 15:
        bg = "linear-gradient(90deg, #165b33, #2ecc71)"
    elif remaining > 7:
        bg = "linear-gradient(90deg, #d4a017, #f8b229)"
    else:
        bg = "linear-gradient(90deg, #8b0000, #ff3b3b)"
    st.markdown(f'<div class="timer-box" style="background: {bg};">⏳ {remaining}s remaining</div>', unsafe_allow_html=True)

def render_question_card(q_idx, include_stage=True):
    q = QUESTIONS_DATA[q_idx]
    icons_html = "".join([
        f'<span class="q-icon {q["anim"]}" style="animation-delay: {i * 0.15}s;">{ic}</span>'
        for i, ic in enumerate(q["icons"])
    ])
    stage_html = f'<div class="q-anim-stage">{icons_html}</div>' if include_stage else ""
    st.markdown(f"""
    <!-- q_card_{q_idx}_{state['phase']} -->
    <div class="question-jump-card">
        <div class="q-badge">🎄 Question {q_idx + 1} of {len(QUESTIONS_DATA)} • {q["badge"]}</div>
        <div class="q-en">{q_idx + 1}. {q["en"]}</div>
        <div class="q-si">{q["si"]}</div>
        {stage_html}
    </div>
    """, unsafe_allow_html=True)

def render_top5_bars(vote_list, title="🎄 Live Top 5"):
    st.markdown(f'<div class="section-heading">{title}</div>', unsafe_allow_html=True)
    if not vote_list:
        notice_box("🎅 Waiting for votes to come in...", "info")
        return

    counts = Counter(vote_list)
    top_count = max(counts.values())
    top5 = counts.most_common(5)
    total = len(vote_list)
    bar_colors = [
        "linear-gradient(90deg, #bb2528, #ff4d4d)",
        "linear-gradient(90deg, #165b33, #2ecc71)",
        "linear-gradient(90deg, #d4a017, #f8b229)",
        "linear-gradient(90deg, #8b0000, #e74c3c)",
        "linear-gradient(90deg, #146b3a, #27ae60)",
    ]
    medals = ["🥇", "🥈", "🥉", "4️⃣", "5️⃣"]
    for i, (name, count) in enumerate(top5):
        pct = round((count / total) * 100)
        color = bar_colors[0] if count == top_count else bar_colors[i % len(bar_colors)]
        medal = "🥇" if count == top_count else medals[i]
        st.markdown(f"""
        <div class="vote-row">
            <div class="vote-label">
                <span>{medal} {name}</span>
                <span>{count} vote(s) — {pct}%</span>
            </div>
            <div class="bar-bg">
                <div class="bar-fill" style="width: {pct}%; background: {color};"></div>
            </div>
        </div>
        """, unsafe_allow_html=True)

def render_winner_banner(vote_list, q_idx):
    if not vote_list:
        notice_box("⚠️ No votes were cast for this question.", "warn")
        return
    q = QUESTIONS_DATA[q_idx]
    winners, top_count, total = get_top_winners(vote_list)
    winners_display = " & ".join(winners)
    title_label = "TIE — JOINT WINNERS!" if len(winners) > 1 else "WINNER!"
    pct = round((top_count / total) * 100)
    each_text = " each" if len(winners) > 1 else ""

    st.markdown(f"""
    <!-- winner_{q_idx} -->
    <div class="winner-card">
        <div class="winner-title">🎄 {q["badge"]} — {title_label} 🎄</div>
        <div class="winner-name">🏆 {winners_display} 🏆</div>
        <div class="winner-stats">{top_count} out of {total} votes{each_text} ({pct}%)</div>
    </div>
    """, unsafe_allow_html=True)

# --- SIDEBAR: HOST LOGIN & SOUND CONTROLS ---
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
            if pin == HOST_PIN:
                st.session_state["host_unlocked"] = True
                st.rerun()
            else:
                st.sidebar.error("Incorrect PIN!")

st.sidebar.divider()
default_sound = True if is_host else False
sound_on = st.sidebar.toggle("🎵 Christmas Music (Jingle Bells)", value=default_sound)

# ================= PLAYER PHONE FRAGMENT =================
@st.fragment(run_every=1)
def live_player_area():
    q_idx = state["current_q_index"]
    phase = state["phase"]
    player_name = st.session_state.get("player_name")

    if player_name and player_name not in state["players"]:
        st.session_state["player_name"] = None
        player_name = None

    if phase == "lobby":
        if not player_name:
            st.markdown('<div class="section-heading">🎅 Enter your name to join the Christmas Party!</div>', unsafe_allow_html=True)
            with st.form("join_form", clear_on_submit=True):
                name_input = st.text_input("Your Name (e.g., Nisala, Srinath, Rumesh):")
                if st.form_submit_button("Join Party Game 🎁", use_container_width=True):
                    cleaned = name_input.strip().title()
                    if not cleaned:
                        notice_box("⚠️ Please enter your name.", "warn")
                    elif cleaned in state["players"]:
                        st.session_state["player_name"] = cleaned
                        st.rerun()
                    else:
                        state["players"].append(cleaned)
                        st.session_state["player_name"] = cleaned
                        st.rerun()
        else:
            notice_box(f"🎄 Merry Christmas <b>{player_name}</b>! Look at the projector — game starts soon!", "success")

        st.divider()
        st.markdown(f'<div class="section-heading">🎄 Joined Teammates ({len(state["players"])})</div>', unsafe_allow_html=True)
        if state["players"]:
            pills = "".join([f'<span class="player-pill">🎄 {p}</span>' for p in state["players"]])
            st.markdown(pills, unsafe_allow_html=True)
        else:
            notice_box("🎅 Waiting for players to join...", "info")

    elif phase == "voting":
        if not player_name:
            notice_box("⚠️ Game is already in progress! Check the projector screen.", "warn")
            return

        remaining = get_remaining_seconds()
        q_votes_dict = state["votes"].setdefault(q_idx, {})
        has_voted = player_name in q_votes_dict

        render_question_card(q_idx, include_stage=True)
        render_timer(remaining)

        if has_voted or remaining == 0:
            if has_voted:
                notice_box(f"✅ You voted for <b>{q_votes_dict[player_name]}</b>!", "success")
            else:
                notice_box("⏰ Time's up!", "error")
            render_top5_bars(list(q_votes_dict.values()), title="🎄 Present Voting — Top 5")
        else:
            st.markdown(f"<p style='font-weight:800; color:#1e272e !important;'>Playing as <b>{player_name}</b> — Tap a teammate to vote:</p>", unsafe_allow_html=True)
            for option_name in state["players"]:
                if st.button(f"🎁 {option_name}", key=f"vote_btn_{q_idx}_{option_name}", use_container_width=True):
                    state["votes"].setdefault(q_idx, {})[player_name] = option_name
                    st.rerun()

    elif phase == "winner":
        q_votes = list(state["votes"].get(q_idx, {}).values())
        render_question_card(q_idx, include_stage=False)
        render_winner_banner(q_votes, q_idx)
        render_top5_bars(q_votes, title="📊 Top 5 Results")

    elif phase == "summary":
        notice_box("🎅 Ho Ho Ho! All 15 awards are complete! Look at the projector for the Grand Winners Board!", "success")

# ================= HOST PROJECTOR FRAGMENT (LANDSCAPE) =================
@st.fragment(run_every=1)
def live_host_area():
    q_idx = state["current_q_index"]
    phase = state["phase"]

    snow_token = f"{phase}_{q_idx}"
    if st.session_state.get("last_snow_token") != snow_token and phase in ("voting", "winner", "summary"):
        st.session_state["last_snow_token"] = snow_token
        st.snow()

    # --- LOBBY ---
    if phase == "lobby":
        left, right = st.columns([1, 1.5], gap="large")
        with left:
            st.markdown('<div class="section-heading">📱 Scan QR to Join the Party!</div>', unsafe_allow_html=True)
            app_url = st.text_input("Game URL:", value=DEFAULT_APP_URL)
            st.image(make_qr(app_url), width=290)
            st.caption("Open phone camera → Scan QR → Enter your name!")

        with right:
            st.markdown(f'<div class="section-heading">🎅 Joined CSSD Players ({len(state["players"])})</div>', unsafe_allow_html=True)
            st.caption("Host can remove duplicate/typo names below (players join from their phones).")

            if not state["players"]:
                notice_box("🎄 Waiting for CSSD teammates to scan and join...", "info")
            else:
                p_cols = st.columns(2)
                for idx, p in enumerate(list(state["players"])):
                    with p_cols[idx % 2]:
                        c1, c2 = st.columns([3.5, 1])
                        c1.markdown(f'<span class="player-pill">🎄 {p}</span>', unsafe_allow_html=True)
                        if c2.button("🗑️", key=f"del_{p}", help=f"Remove {p}"):
                            state["players"].remove(p)
                            st.rerun()

            st.divider()
            can_start = len(state["players"]) >= 2
            if st.button("🚀 Start CSSD Christmas Party Game! (Question 1)", type="primary", use_container_width=True, disabled=not can_start):
                state["current_q_index"] = 0
                state["phase"] = "voting"
                state["q_start_time"] = time.time()
                st.rerun()
            if not can_start:
                st.caption("Need at least 2 joined players to start.")

    # --- VOTING ---
    elif phase == "voting":
        remaining = get_remaining_seconds()
        q_votes_dict = state["votes"].setdefault(q_idx, {})
        vote_list = list(q_votes_dict.values())

        left, right = st.columns([1.25, 1], gap="large")
        with left:
            render_question_card(q_idx, include_stage=True)
            render_timer(remaining)
            st.markdown(f'<div class="section-heading">🎁 Votes In: {len(vote_list)} / {len(state["players"])}</div>', unsafe_allow_html=True)
            if st.button("⏹️ End Timer & Reveal Winner Now", type="primary", use_container_width=True):
                state["phase"] = "winner"
                st.rerun()

        with right:
            render_top5_bars(vote_list, title="🎄 Live Top 5 Race")

        if remaining == 0 or (len(state["players"]) > 0 and len(vote_list) >= len(state["players"])):
            state["phase"] = "winner"
            st.rerun()

    # --- WINNER ---
    elif phase == "winner":
        vote_list = list(state["votes"].get(q_idx, {}).values())
        play_winner_fanfare(q_idx)

        left, right = st.columns([1.25, 1], gap="large")
        with left:
            render_question_card(q_idx, include_stage=True)
            render_winner_banner(vote_list, q_idx)
        with right:
            render_top5_bars(vote_list, title="📊 Final Top 5 Breakdown")
            st.divider()
            if q_idx < len(QUESTIONS_DATA) - 1:
                if st.button(f"▶️ Jump to Question {q_idx + 2} (30s Timer) 🎄", type="primary", use_container_width=True):
                    state["current_q_index"] += 1
                    state["phase"] = "voting"
                    state["q_start_time"] = time.time()
                    st.rerun()
            else:
                if st.button("🏆 Reveal All 15 CSSD Christmas Winners!", type="primary", use_container_width=True):
                    state["phase"] = "summary"
                    st.rerun()

    # --- FINAL SUMMARY (SHOWS ALL TIED 1ST PLACE WINNERS TOO) ---
    elif phase == "summary":
        st.markdown("<h2 style='text-align:center; color:#8b0000 !important;'>🎄 CSSD 2026 Christmas Hall of Fame 🎅</h2>", unsafe_allow_html=True)
        summary_gradients = [
            "linear-gradient(135deg, #bb2528, #8b0000)",
            "linear-gradient(135deg, #165b33, #0b3d2e)",
            "linear-gradient(135deg, #c79100, #8c6200)",
        ]
        cols = st.columns(3, gap="medium")
        for i, q in enumerate(QUESTIONS_DATA):
            q_votes = list(state["votes"].get(i, {}).values())
            bg = summary_gradients[i % len(summary_gradients)]
            icon = q["icons"][0]
            if q_votes:
                winners, top_count, total = get_top_winners(q_votes)
                winners_str = " & ".join(winners)
                winner_text = f"🥇 {winners_str} ({top_count}/{total})"
            else:
                winner_text = "No votes"
            cols[i % 3].markdown(f"""
            <div class="summary-card" style="background: {bg}; animation-delay: {i * 0.06}s;">
                <div style="font-size: 0.9rem; opacity: 0.95; font-weight:700;">Q{i+1} {icon} {q['en']}</div>
                <div style="font-size: 1.45rem; font-weight: 900; margin-top: 6px;">{winner_text}</div>
            </div>
            """, unsafe_allow_html=True)

        st.divider()
        if st.button("🔄 Reset & Play Again (Keep Joined Players)", use_container_width=True):
            state["current_q_index"] = 0
            state["phase"] = "lobby"
            state["q_start_time"] = None
            state["votes"] = {}
            for k in list(st.session_state.keys()):
                if str(k).startswith("fanfare_played_"):
                    del st.session_state[k]
            st.rerun()

# ================= MAIN ROUTER =================
if mode == "🎮 Player (Phone)" or not is_host:
    st.markdown("""
    <style>
    .block-container { max-width: 680px !important; padding: 1.5rem 1.3rem !important; }
    </style>
    """, unsafe_allow_html=True)

    st.markdown('<div class="fun-title-wrap">🎄 <span class="fun-title-text">CSSD Christmas Party 2026</span> 🎅</div>', unsafe_allow_html=True)
    st.markdown('<div class="fun-subtitle">✨ Vote, Laugh & Celebrate Together ✨</div>', unsafe_allow_html=True)
    render_christmas_bgm(sound_on)

    if mode == "🔒 Host (Projector)" and not is_host:
        notice_box("🔒 Projector Host view is locked. Open the top-left sidebar (<b>&gt;</b>) and enter the Host PIN.", "warn")
        st.stop()
    live_player_area()
else:
    st.markdown("""
    <style>
    .block-container { max-width: 96% !important; padding: 1.6rem 2.6rem !important; }
    </style>
    """, unsafe_allow_html=True)

    st.markdown('<div class="fun-title-wrap">🎄 <span class="fun-title-text">CSSD Christmas Party Game 2026</span> 🎅</div>', unsafe_allow_html=True)
    st.markdown('<div class="fun-subtitle">❄️ Live Projector Edition • Merry Christmas CSSD Team! ❄️</div>', unsafe_allow_html=True)
    render_christmas_bgm(sound_on)
    live_host_area()
