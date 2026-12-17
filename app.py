import time
import streamlit as st
import qrcode
from io import BytesIO
from collections import Counter

st.set_page_config(page_title="Department Fun Game", page_icon="🎉", layout="centered")

# --- HOST ACCESS PIN (Change this to anything you want) ---
HOST_PIN = "1234"
QUESTION_DURATION = 30  # seconds

# --- CUSTOM CSS: LIVE ANIMATED BACKGROUND, FLOATING EMOJIS & FUN CARDS ---
st.markdown("""
<style>
.stApp {
    background: linear-gradient(-45deg, #ff9a9e, #fad0c4, #a18cd1, #84fab0, #8fd3f4, #f6d365);
    background-size: 400% 400%;
    animation: partyBG 12s ease infinite;
}
@keyframes partyBG {
    0% { background-position: 0% 50%; }
    50% { background-position: 100% 50%; }
    100% { background-position: 0% 50%; }
}
.block-container {
    background: rgba(255, 255, 255, 0.90);
    backdrop-filter: blur(12px);
    border-radius: 24px;
    padding: 2rem 2.2rem !important;
    margin-top: 1.5rem;
    margin-bottom: 2rem;
    box-shadow: 0 15px 40px rgba(0, 0, 0, 0.15);
    position: relative;
    z-index: 2;
}
.emoji-bg {
    position: fixed;
    top: 0; left: 0; width: 100%; height: 100%;
    pointer-events: none; overflow: hidden; z-index: 0;
}
.emoji {
    position: absolute; bottom: -60px; font-size: 2.2rem; opacity: 0.7;
    animation: floatUp linear infinite;
}
@keyframes floatUp {
    0% { transform: translateY(0) rotate(0deg); opacity: 0; }
    15% { opacity: 0.8; }
    85% { opacity: 0.8; }
    100% { transform: translateY(-115vh) rotate(360deg); opacity: 0; }
}
.fun-title {
    text-align: center; font-size: 2.4rem; font-weight: 900; color: #2d3436;
    animation: bounceTitle 2.2s ease-in-out infinite; margin-bottom: 0.4rem;
}
@keyframes bounceTitle {
    0%, 100% { transform: translateY(0); }
    50% { transform: translateY(-6px); }
}
.timer-box {
    text-align: center;
    font-size: 2rem;
    font-weight: 900;
    padding: 12px 24px;
    border-radius: 16px;
    color: white;
    margin: 10px 0 20px 0;
    box-shadow: 0 6px 20px rgba(0,0,0,0.15);
}
.winner-card {
    background: linear-gradient(135deg, #ff6b6b 0%, #feca57 35%, #48dbfb 70%, #ff9ff3 100%);
    background-size: 200% 200%;
    padding: 32px 22px; border-radius: 22px; text-align: center; color: #1e272e;
    box-shadow: 0 12px 35px rgba(255, 107, 107, 0.4);
    margin: 18px 0 25px 0;
    animation: winnerPulse 2s ease-in-out infinite, partyBG 6s ease infinite;
}
@keyframes winnerPulse {
    0%, 100% { transform: scale(1); }
    50% { transform: scale(1.03); }
}
.winner-title { font-size: 1.15rem; font-weight: 800; letter-spacing: 1.5px; text-transform: uppercase; }
.winner-name { font-size: 3.1rem; font-weight: 900; margin: 4px 0; color: #111; }
.winner-stats {
    font-size: 1.15rem; font-weight: 700; margin-top: 8px;
    background: rgba(255, 255, 255, 0.85); display: inline-block;
    padding: 6px 18px; border-radius: 50px;
}
.vote-row { margin-bottom: 12px; }
.vote-label {
    font-size: 1.05rem; font-weight: 700; margin-bottom: 4px;
    display: flex; justify-content: space-between; color: #2d3436;
}
.bar-bg { background-color: #dfe6e9; border-radius: 14px; height: 26px; width: 100%; overflow: hidden; }
.bar-fill { height: 100%; border-radius: 14px; transition: width 0.4s ease-in-out; }
.player-pill {
    display: inline-block;
    background: linear-gradient(135deg, #6c5ce7, #a29bfe);
    color: white; font-weight: 700; padding: 8px 16px;
    border-radius: 50px; margin: 5px; font-size: 1rem;
    box-shadow: 0 4px 10px rgba(108, 92, 231, 0.3);
}
.summary-card {
    padding: 18px 22px; border-radius: 16px; margin-bottom: 14px;
    color: #fff; box-shadow: 0 6px 18px rgba(0,0,0,0.15);
}
</style>

<div class="emoji-bg">
    <div class="emoji" style="left: 5%; animation-duration: 9s; animation-delay: 0s;">🎉</div>
    <div class="emoji" style="left: 15%; animation-duration: 12s; animation-delay: 2s;">😂</div>
    <div class="emoji" style="left: 28%; animation-duration: 10s; animation-delay: 4s;">🎈</div>
    <div class="emoji" style="left: 42%; animation-duration: 14s; animation-delay: 1s;">🥳</div>
    <div class="emoji" style="left: 58%; animation-duration: 11s; animation-delay: 3s;">✨</div>
    <div class="emoji" style="left: 72%; animation-duration: 13s; animation-delay: 0.5s;">🏆</div>
    <div class="emoji" style="left: 85%; animation-duration: 9.5s; animation-delay: 2.5s;">🎊</div>
    <div class="emoji" style="left: 93%; animation-duration: 12.5s; animation-delay: 1.5s;">🔥</div>
</div>
""", unsafe_allow_html=True)

# --- SHARED LIVE GAME STATE ---
@st.cache_resource
def get_game_state():
    return {
        "questions": [
            "Who is the most innocent person in the department?",
            "Who is most likely to be late to a morning meeting?",
            "Who drinks the most tea or coffee?",
            "Who is the funniest person in the team?",
            "Who always knows the latest office gossip?",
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
        bg = "linear-gradient(90deg, #00b894, #00cec9)"
    elif remaining > 7:
        bg = "linear-gradient(90deg, #fdcb6e, #e17055)"
    else:
        bg = "linear-gradient(90deg, #d63031, #ff7675)"
    st.markdown(f'<div class="timer-box" style="background: {bg};">⏳ {remaining}s remaining</div>', unsafe_allow_html=True)

def render_top5_bars(vote_list, title="🔥 Live Top 5"):
    st.subheader(title)
    if not vote_list:
        st.info("Waiting for votes to come in...")
        return

    counts = Counter(vote_list)
    top5 = counts.most_common(5)
    total = len(vote_list)
    bar_colors = [
        "linear-gradient(90deg, #ff6b6b, #ee5253)",
        "linear-gradient(90deg, #48dbfb, #0abde3)",
        "linear-gradient(90deg, #feca57, #ff9f43)",
        "linear-gradient(90deg, #1dd1a1, #10ac84)",
        "linear-gradient(90deg, #ff9ff3, #f368e0)",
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

def render_winner_banner(vote_list, show_balloons=False):
    if not vote_list:
        st.warning("No votes were cast for this question.")
        return
    if show_balloons:
        st.balloons()
    winner_name, winner_count = Counter(vote_list).most_common(1)[0]
    total = len(vote_list)
    st.markdown(f"""
    <div class="winner-card">
        <div class="winner-title">🏆 Most Voted Winner 🏆</div>
        <div class="winner-name">{winner_name}</div>
        <div class="winner-stats">{winner_count} out of {total} votes ({round(winner_count/total*100)}%)</div>
    </div>
    """, unsafe_allow_html=True)

# --- SIDEBAR: LOCKED HOST LOGIN ---
st.sidebar.title("🎉 Party Game")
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

    # Sync if player was deleted by host
    if player_name and player_name not in state["players"]:
        st.session_state["player_name"] = None
        player_name = None

    # --- LOBBY ---
    if phase == "lobby":
        if not player_name:
            st.subheader("👋 Enter your name to join the game!")
            with st.form("join_form", clear_on_submit=True):
                name_input = st.text_input("Your Name (e.g., Nisala, Srinath, Rumesh):")
                if st.form_submit_button("Join Game 🚀", use_container_width=True):
                    cleaned = name_input.strip().title()
                    if not cleaned:
                        st.warning("Please enter your name.")
                    elif cleaned in state["players"]:
                        # Re-claim existing name cleanly
                        st.session_state["player_name"] = cleaned
                        st.rerun()
                    else:
                        state["players"].append(cleaned)
                        st.session_state["player_name"] = cleaned
                        st.rerun()
        else:
            st.success(f"✅ Welcome **{player_name}**! Waiting for Host to start...")

        st.divider()
        st.subheader(f"Joined Employees ({len(state['players'])})")
        if state["players"]:
            pills = "".join([f'<span class="player-pill">👤 {p}</span>' for p in state["players"]])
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
            # Show live Top 5 after voting
            render_top5_bars(list(q_votes_dict.values()), title="🔥 Present Voting — Top 5")
            st.caption("Updates live automatically. Waiting for Host to reveal winner...")
        else:
            st.write("Tap an employee's name to vote:")
            for option_name in state["players"]:
                if st.button(f"👉 {option_name}", key=f"vote_btn_{q_idx}_{option_name}", use_container_width=True):
                    state["votes"].setdefault(q_idx, {})[player_name] = option_name
                    st.rerun()

    # --- WINNER PHASE ---
    elif phase == "winner":
        q_votes = list(state["votes"].get(q_idx, {}).values())
        st.caption(f"Question {q_idx + 1} of {len(questions)}")
        st.subheader(f"{q_idx + 1}. {questions[q_idx]}")
        render_winner_banner(q_votes, show_balloons=False)
        render_top5_bars(q_votes, title="📊 Top 5 Results")
        st.info("Waiting for Host to start the next question...")

    # --- SUMMARY PHASE ---
    elif phase == "summary":
        st.balloons()
        st.success("🏁 All 5 questions are complete! Check the big screen for all 5 winners!")

@st.fragment(run_every=1)
def live_host_area():
    q_idx = state["current_q_index"]
    phase = state["phase"]

    # --- LOBBY ---
    if phase == "lobby":
        with st.expander("📱 Show QR Code for Employees to Join", expanded=True):
            app_url = st.text_input("Game URL (Use your Network URL or Streamlit Cloud link):", value="http://localhost:8501")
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
                c1.markdown(f'<span class="player-pill">👤 {p}</span>', unsafe_allow_html=True)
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
        render_top5_bars(vote_list, title="🔥 Live Top 5")

        # Auto-advance to winner screen when timer hits 0 or everyone voted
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
        render_winner_banner(vote_list, show_balloons=True)
        render_top5_bars(vote_list, title="📊 Top 5 Results")

        st.divider()
        if q_idx < len(questions) - 1:
            if st.button(f"▶️ Start Question {q_idx + 2} (30s Timer)", type="primary", use_container_width=True):
                state["current_q_index"] += 1
                state["phase"] = "voting"
                state["q_start_time"] = time.time()
                st.rerun()
        else:
            if st.button("🏆 Show All 5 Winners", type="primary", use_container_width=True):
                state["phase"] = "summary"
                st.rerun()

    # --- FINAL SUMMARY ---
    elif phase == "summary":
        st.balloons()
        st.header("🏆 Final Winners Board 🏆")
        summary_gradients = [
            "linear-gradient(135deg, #ff6b6b, #ee5253)",
            "linear-gradient(135deg, #48dbfb, #0abde3)",
            "linear-gradient(135deg, #feca57, #ff9f43)",
            "linear-gradient(135deg, #1dd1a1, #10ac84)",
            "linear-gradient(135deg, #ff9ff3, #f368e0)",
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
if mode == "🎮 Player (Phone)" or not is_host:
    st.markdown('<div class="fun-title">🎉 Department Fun Game!</div>', unsafe_allow_html=True)
    if mode == "🔒 Host (Big Screen)" and not is_host:
        st.warning("🔒 Host controls are locked. Enter the correct PIN in the sidebar to access hosting mode.")
        st.stop()
    live_player_area()
else:
    st.markdown('<div class="fun-title">📺 Host Control Screen</div>', unsafe_allow_html=True)
    live_host_area()