import time
import streamlit as st
import qrcode
from io import BytesIO
from collections import Counter

st.set_page_config(page_title="CSSD Christmas Party Game 2026", page_icon="🎄", layout="centered")

# --- HOST ACCESS PIN (Change this to anything you want) ---
HOST_PIN = "1234"
QUESTION_DURATION = 30  # seconds

# --- CUSTOM CSS: CHRISTMAS WINTER BACKGROUND, FALLING SNOW & FESTIVE CARDS ---
st.markdown("""
<style>
.stApp {
    background: linear-gradient(-45deg, #0b3d2e, #165b33, #7a0000, #bb2528, #146b3a, #0f2027);
    background-size: 400% 400%;
    animation: xmasBG 16s ease infinite;
}
@keyframes xmasBG {
    0% { background-position: 0% 50%; }
    50% { background-position: 100% 50%; }
    100% { background-position: 0% 50%; }
}
.block-container {
    background: rgba(255, 252, 247, 0.93);
    backdrop-filter: blur(12px);
    border-radius: 24px;
    border: 3px solid #f8b229;
    padding: 2rem 2.2rem !important;
    margin-top: 1.5rem;
    margin-bottom: 2rem;
    box-shadow: 0 18px 45px rgba(0, 0, 0, 0.35);
    position: relative;
    z-index: 2;
}

/* Falling Snowflakes & Holiday Icons */
.snow-bg {
    position: fixed;
    top: 0; left: 0; width: 100%; height: 100%;
    pointer-events: none; overflow: hidden; z-index: 0;
}
.flake {
    position: absolute; top: -60px; font-size: 1.6rem; opacity: 0.85;
    animation: fallDown linear infinite;
}
@keyframes fallDown {
    0% { transform: translateY(0) translateX(0) rotate(0deg); opacity: 0; }
    10% { opacity: 0.9; }
    50% { transform: translateY(55vh) translateX(25px) rotate(180deg); opacity: 0.9; }
    90% { opacity: 0.85; }
    100% { transform: translateY(115vh) translateX(-15px) rotate(360deg); opacity: 0; }
}

/* Festive Christmas Title */
.fun-title {
    text-align: center;
    font-size: 2.3rem;
    font-weight: 900;
    background: linear-gradient(90deg, #b30000, #165b33, #d4a017, #b30000);
    background-size: 200% auto;
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    animation: shineTitle 4s linear infinite, bounceTitle 2.4s ease-in-out infinite;
    margin-bottom: 0.2rem;
}
@keyframes shineTitle {
    to { background-position: 200% center; }
}
@keyframes bounceTitle {
    0%, 100% { transform: translateY(0); }
    50% { transform: translateY(-5px); }
}
.fun-subtitle {
    text-align: center;
    font-size: 1rem;
    font-weight: 700;
    color: #165b33;
    letter-spacing: 1px;
    margin-bottom: 1.2rem;
}

.timer-box {
    text-align: center;
    font-size: 2rem;
    font-weight: 900;
    padding: 12px 24px;
    border-radius: 16px;
    color: white;
    margin: 10px 0 20px 0;
    box-shadow: 0 6px 20px rgba(0,0,0,0.2);
    border: 2px solid rgba(255,255,255,0.6);
}
.winner-card {
    background: linear-gradient(135deg, #bb2528 0%, #d42426 30%, #f8b229 65%, #165b33 100%);
    background-size: 200% 200%;
    padding: 32px 22px; border-radius: 22px; text-align: center; color: #fff;
    border: 3px solid #f8b229;
    box-shadow: 0 12px 35px rgba(187, 37, 40, 0.45);
    margin: 18px 0 25px 0;
    animation: winnerPulse 2s ease-in-out infinite, xmasBG 6s ease infinite;
}
@keyframes winnerPulse {
    0%, 100% { transform: scale(1); }
    50% { transform: scale(1.03); }
}
.winner-title { font-size: 1.15rem; font-weight: 800; letter-spacing: 1.5px; text-transform: uppercase; text-shadow: 0 2px 6px rgba(0,0,0,0.3); }
.winner-name { font-size: 3.1rem; font-weight: 900; margin: 4px 0; color: #fff; text-shadow: 0 3px 10px rgba(0,0,0,0.35); }
.winner-stats {
    font-size: 1.15rem; font-weight: 800; margin-top: 8px; color: #165b33;
    background: rgba(255, 255, 255, 0.92); display: inline-block;
    padding: 6px 18px; border-radius: 50px;
}
.vote-row { margin-bottom: 12px; }
.vote-label {
    font-size: 1.05rem; font-weight: 700; margin-bottom: 4px;
    display: flex; justify-content: space-between; color: #2d3436;
}
.bar-bg { background-color: #e8e2d9; border-radius: 14px; height: 26px; width: 100%; overflow: hidden; }
.bar-fill { height: 100%; border-radius: 14px; transition: width 0.4s ease-in-out; }
.player-pill {
    display: inline-block;
    background: linear-gradient(135deg, #165b33, #1e824c);
    color: white; font-weight: 700; padding: 8px 16px;
    border: 2px solid #f8b229;
    border-radius: 50px; margin: 5px; font-size: 1rem;
    box-shadow: 0 4px 10px rgba(22, 91, 51, 0.3);
}
.summary-card {
    padding: 18px 22px; border-radius: 16px; margin-bottom: 14px;
    color: #fff; border: 2px solid rgba(248, 178, 41, 0.85);
    box-shadow: 0 6px 18px rgba(0,0,0,0.18);
}
</style>

<div class="snow-bg">
    <div class="flake" style="left: 4%; animation-duration: 9s; animation-delay: 0s; font-size: 1.8rem;">❄️</div>
    <div class="flake" style="left: 12%; animation-duration: 13s; animation-delay: 2s;">🎄</div>
    <div class="flake" style="left: 22%; animation-duration: 10s; animation-delay: 4s; font-size: 1.4rem;">❄️</div>
    <div class="flake" style="left: 33%; animation-duration: 14s; animation-delay: 1s;">⭐</div>
    <div class="flake" style="left: 45%; animation-duration: 11s; animation-delay: 3s; font-size: 2rem;">❄️</div>
    <div class="flake" style="left: 56%; animation-duration: 12s; animation-delay: 0.5s;">🎁</div>
    <div class="flake" style="left: 67%; animation-duration: 9.5s; animation-delay: 2.5s; font-size: 1.5rem;">❄️</div>
    <div class="flake" style="left: 77%; animation-duration: 15s; animation-delay: 1.5s;">🎅</div>
    <div class="flake" style="left: 86%; animation-duration: 10.5s; animation-delay: 3.5s; font-size: 1.9rem;">❄️</div>
    <div class="flake" style="left: 94%; animation-duration: 13.5s; animation-delay: 0.8s;">🔔</div>
</div>
""", unsafe_allow_html=True)

# --- SHARED LIVE GAME STATE ---
@st.cache_resource
def get_game_state():
    return {
        "questions": [
            "Who always shows up the moment snacks arrive?\nකෑම එකක් ගෙනාව ගමන් ඉවෙන් වගේ මුලින්ම එතැනට එන්නේ කවුද?",
            "Who disappears the second office hours end?\nඔෆිස් ඉවර වෙන වෙලාවට හරියටම අතුරුදහන් වෙන්නේ කවුද?",
            "Who looks the busiest while doing nothing?\nමොකුත් නොකර ගොඩක් බිසී වගේ පෙන්නන්නේ කවුද?",
            "Who makes confident predictions that always turn out completely wrong?\nලොකු විශ්වාසයකින් අනාවැකි කියලා හැමදාම ඒකේ අනිත් පැත්ත වෙන්නේ කාටද?",
            "Who always has an \"urgent family function\" on office trip days?\nඔෆිස් ට්‍රිප් එකක් දාපු ගමන් \"හදිසි ගෙදර වැඩක්\" වැටෙන්නේ කාටද?",
            "Who suddenly has free time the second a girl asks for help?\nගෑනු ළමයෙක් උදව්වක් ඉල්ලපු ගමන් හදිසියේම ෆ්‍රී වෙන්නේ කවුද?",
            "Which teammate would you want with you on a deserted island?\nපාලු දූපතක තනි වුණොත් ඔයා ළඟින්ම තියාගන්න කැමති කාවද?",
            "Whose smile or laugh can instantly fix a stressful day?\nහිනාවෙන් හරි කතාවෙන් හරි ඔෆිස් එකේ ස්ට්‍රෙස් එක නැති කරන්නේ කවුද?",
            "Who is always the first to drop everything and help a teammate?\nතමන්ගේ වැඩේ පැත්තකින් තියලා හැමෝටම උදව් කරන්න දුවගෙන එන්නේ කවුද?",
            "Who quietly handles the hardest tasks without complaining?\nකිසිම කෙඳිරියක් නැතුව අමාරුම වැඩ ටික කරලා දෙන්නේ කවුද?",
            "CSSD King 2026",
            "CSSD Queen 2026",
            "CSSD Best Drinker of 2026",
            "CSSD Best Dancer of 2026",
            "CSSD Best Singer of 2026",
        ],
        "players": [],           # List of joined employee names
        "current_q_index": 0,
        "phase": "lobby",        # "lobby" -> "voting" -> "winner" -> "summary"
        "q_start_time": None,    # Timestamp when current question started
        "votes": {}              # {q_index: {"voter_name": "voted_for_name"}}
    }

state = get_game_state()
questions = state["questions"]

# --- HELPERS ---
def make_qr(url: str):
    qr = qrcode.make(url)
    buf = BytesIO()
    qr.save(buf, format="PNG")
    return buf.getvalue()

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
        bg = "linear-gradient(90deg, #8b0000, #e74c3c)"
    st.markdown(f'<div class="timer-box" style="background: {bg};">⏳ {remaining}s remaining</div>', unsafe_allow_html=True)

def render_top5_bars(vote_list, title="🎄 Live Top 5"):
    st.subheader(title)
    if not vote_list:
        st.info("Waiting for votes to come in...")
        return

    counts = Counter(vote_list)
    top5 = counts.most_common(5)
    total = len(vote_list)
    bar_colors = [
        "linear-gradient(90deg, #bb2528, #e74c3c)",
        "linear-gradient(90deg, #165b33, #27ae60)",
        "linear-gradient(90deg, #d4a017, #f8b229)",
        "linear-gradient(90deg, #8b0000, #c0392b)",
        "linear-gradient(90deg, #146b3a, #2ecc71)",
    ]
    medals = ["🥇", "🥈", "🥉", "4️⃣", "5️⃣"]
    for i, (name, count) in enumerate(top5):
        pct = round((count / total) * 100)
        color = bar_colors[i % len(bar_colors)]
        st.markdown(f"""
        <div class="vote-row">
            <div class="vote-label">
                <span>{medals[i]} {name}</span>
                <span>{count} vote(s) — {pct}%</span>
            </div>
            <div class="bar-bg">
                <div class="bar-fill" style="width: {pct}%; background: {color};"></div>
            </div>
        </div>
        """, unsafe_allow_html=True)

def render_winner_banner(vote_list, show_snow=False):
    if not vote_list:
        st.warning("No votes were cast for this question.")
        return
    if show_snow:
        st.snow()
    winner_name, winner_count = Counter(vote_list).most_common(1)[0]
    total = len(vote_list)
    st.markdown(f"""
    <div class="winner-card">
        <div class="winner-title">🎄 Most Voted Winner 🎄</div>
        <div class="winner-name">{winner_name}</div>
        <div class="winner-stats">{winner_count} out of {total} votes ({round(winner_count/total*100)}%)</div>
    </div>
    """, unsafe_allow_html=True)

# --- SIDEBAR: LOCKED HOST LOGIN ---
st.sidebar.title("🎄 CSSD Party Game")
mode = st.sidebar.radio("Select Mode", ["🎮 Player (Phone)", "🔒 Host (Big Screen)"])

is_host = False
if mode == "🔒 Host (Big Screen)":
    if st.session_state.get("host_unlocked"):
        is_host = True
        if st.sidebar.button("Log Out Host"):
            st.session_state["host_unlocked"] = False
            st.rerun()
    else:
        st.sidebar.info("Enter Host PIN to unlock controls.")
        pin = st.sidebar.text_input("Host PIN", type="password")
        if st.sidebar.button("Unlock Host Mode"):
            if pin == HOST_PIN:
                st.session_state["host_unlocked"] = True
                st.rerun()
            else:
                st.sidebar.error("Incorrect PIN!")

# ================= AUTO-UPDATING FRAGMENTS =================
@st.fragment(run_every=1)
def live_player_area():
    q_idx = state["current_q_index"]
    phase = state["phase"]
    player_name = st.session_state.get("player_name")

    if player_name and player_name not in state["players"]:
        st.session_state["player_name"] = None
        player_name = None

    # --- LOBBY ---
    if phase == "lobby":
        if not player_name:
            st.subheader("🎅 Enter your name to join the Christmas party!")
            with st.form("join_form", clear_on_submit=True):
                name_input = st.text_input("Your Name (e.g., Nisala, Srinath, Rumesh):")
                if st.form_submit_button("Join Game 🎁", use_container_width=True):
                    cleaned = name_input.strip().title()
                    if not cleaned:
                        st.warning("Please enter your name.")
                    elif cleaned in state["players"]:
                        st.session_state["player_name"] = cleaned
                        st.rerun()
                    else:
                        state["players"].append(cleaned)
                        st.session_state["player_name"] = cleaned
                        st.rerun()
        else:
            st.success(f"✅ Merry Christmas **{player_name}**! Waiting for Host to start...")

        st.divider()
        st.subheader(f"Joined Employees ({len(state['players'])})")
        if state["players"]:
            pills = "".join([f'<span class="player-pill">🎄 {p}</span>' for p in state["players"]])
            st.markdown(pills, unsafe_allow_html=True)
        else:
            st.caption("No players joined yet.")

    # --- VOTING PHASE ---
    elif phase == "voting":
        if not player_name:
            st.warning("The game has already started! Ask the host to wait or check back next round.")
            return

        remaining = get_remaining_seconds()
        q_votes_dict = state["votes"].setdefault(q_idx, {})
        has_voted = player_name in q_votes_dict

        st.caption(f"Question {q_idx + 1} of {len(questions)} • Playing as **{player_name}**")
        st.subheader(f"{q_idx + 1}. {questions[q_idx]}")
        render_timer(remaining)

        if has_voted or remaining == 0:
            if has_voted:
                st.success(f"✅ You voted for **{q_votes_dict[player_name]}**!")
            else:
                st.error("⏰ Time's up!")
            render_top5_bars(list(q_votes_dict.values()), title="🎄 Present Voting — Top 5")
            st.caption("Updates live automatically. Waiting for Host to reveal winner...")
        else:
            st.write("Tap an employee's name to vote:")
            for option_name in state["players"]:
                if st.button(f"🎁 {option_name}", key=f"vote_btn_{q_idx}_{option_name}", use_container_width=True):
                    state["votes"].setdefault(q_idx, {})[player_name] = option_name
                    st.rerun()

    # --- WINNER PHASE ---
    elif phase == "winner":
        q_votes = list(state["votes"].get(q_idx, {}).values())
        st.caption(f"Question {q_idx + 1} of {len(questions)}")
        st.subheader(f"{q_idx + 1}. {questions[q_idx]}")
        render_winner_banner(q_votes, show_snow=False)
        render_top5_bars(q_votes, title="📊 Top 5 Results")
        st.info("Waiting for Host to start the next question...")

    # --- SUMMARY PHASE ---
    elif phase == "summary":
        st.snow()
        st.success("🏁 All 15 questions are complete! Check the big screen for all 15 winners!")

@st.fragment(run_every=1)
def live_host_area():
    q_idx = state["current_q_index"]
    phase = state["phase"]

    # --- LOBBY ---
    if phase == "lobby":
        with st.expander("📱 Show QR Code for Employees to Join", expanded=True):
            app_url = st.text_input(
                "Game URL (Use your Network URL or Streamlit Cloud link):",
                value="https://department-fun-game-hapsa34ctyncyneasdkdc8.streamlit.app"
            )
            st.image(make_qr(app_url), width=220)
            st.caption("Employees scan this, enter their name, and appear below automatically.")

        st.divider()
        st.subheader(f"👥 Joined Players ({len(state['players'])})")
        st.caption("You can **delete** players if needed (players must join themselves—Host cannot add).")

        if not state["players"]:
            st.info("Waiting for employees to join via QR code...")
        else:
            for p in list(state["players"]):
                c1, c2 = st.columns([4, 1])
                c1.markdown(f'<span class="player-pill">🎄 {p}</span>', unsafe_allow_html=True)
                if c2.button("🗑️ Delete", key=f"del_{p}"):
                    state["players"].remove(p)
                    st.rerun()

        st.divider()
        can_start = len(state["players"]) >= 2
        if st.button("🚀 Start Game (Question 1)", type="primary", use_container_width=True, disabled=not can_start):
            state["current_q_index"] = 0
            state["phase"] = "voting"
            state["q_start_time"] = time.time()
            st.rerun()
        if not can_start:
            st.caption("Need at least 2 players to start.")

    # --- VOTING ---
    elif phase == "voting":
        remaining = get_remaining_seconds()
        q_votes_dict = state["votes"].setdefault(q_idx, {})
        vote_list = list(q_votes_dict.values())

        st.caption(f"Question {q_idx + 1} of {len(questions)}")
        st.header(f"{q_idx + 1}. {questions[q_idx]}")
        render_timer(remaining)

        st.write(f"**Votes received:** {len(vote_list)} / {len(state['players'])} players")
        render_top5_bars(vote_list, title="🎄 Live Top 5")

        if remaining == 0 or (len(state["players"]) > 0 and len(vote_list) >= len(state["players"])):
            state["phase"] = "winner"
            st.rerun()

        st.divider()
        if st.button("⏹️ End Timer & Reveal Winner Now", type="primary", use_container_width=True):
            state["phase"] = "winner"
            st.rerun()

    # --- WINNER ---
    elif phase == "winner":
        vote_list = list(state["votes"].get(q_idx, {}).values())
        st.caption(f"Question {q_idx + 1} of {len(questions)}")
        st.header(f"{q_idx + 1}. {questions[q_idx]}")
        render_winner_banner(vote_list, show_snow=True)
        render_top5_bars(vote_list, title="📊 Top 5 Results")

        st.divider()
        if q_idx < len(questions) - 1:
            if st.button(f"▶️ Start Question {q_idx + 2} (30s Timer)", type="primary", use_container_width=True):
                state["current_q_index"] += 1
                state["phase"] = "voting"
                state["q_start_time"] = time.time()
                st.rerun()
        else:
            if st.button("🏆 Show All 15 Winners", type="primary", use_container_width=True):
                state["phase"] = "summary"
                st.rerun()

    # --- FINAL SUMMARY ---
    elif phase == "summary":
        st.snow()
        st.header("🎄 Final Winners Board 🎄")
        summary_gradients = [
            "linear-gradient(135deg, #bb2528, #8b0000)",
            "linear-gradient(135deg, #165b33, #0b3d2e)",
            "linear-gradient(135deg, #d4a017, #b8860b)",
        ]
        for i, q_text in enumerate(questions):
            q_votes = list(state["votes"].get(i, {}).values())
            bg = summary_gradients[i % len(summary_gradients)]
            if q_votes:
                w_name, w_count = Counter(q_votes).most_common(1)[0]
                winner_text = f"🥇 {w_name} ({w_count}/{len(q_votes)} votes)"
            else:
                winner_text = "No votes recorded"
            st.markdown(f"""
            <div class="summary-card" style="background: {bg};">
                <div style="font-size: 0.95rem; opacity: 0.95;">Q{i+1}: {q_text}</div>
                <div style="font-size: 1.75rem; font-weight: 900; margin-top: 4px;">{winner_text}</div>
            </div>
            """, unsafe_allow_html=True)

        if st.button("🔄 Restart Game (Keep Players)", use_container_width=True):
            state["current_q_index"] = 0
            state["phase"] = "lobby"
            state["q_start_time"] = None
            state["votes"] = {}
            st.rerun()

# ================= MAIN ROUTER =================
st.markdown('<div class="fun-title">🎄 CSSD Christmas Party Game 2026 🎅</div>', unsafe_allow_html=True)
st.markdown('<div class="fun-subtitle">✨ Season\'s Greetings • Vote & Celebrate Together ✨</div>', unsafe_allow_html=True)

if mode == "🎮 Player (Phone)" or not is_host:
    if mode == "🔒 Host (Big Screen)" and not is_host:
        st.warning("🔒 Host controls are locked. Enter the correct PIN in the sidebar to access hosting mode.")
        st.stop()
    live_player_area()
else:
    live_host_area()
