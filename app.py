import os
import uuid
import requests
import streamlit as st
from openai import OpenAI

# Toggle this to False once you confirm Google Sheets logging works
SHOW_LOG_STATUS = True

# 1. PAGE SETUP
st.set_page_config(page_title="U.S. STEM Study Abroad Coach", page_icon="🎓")
st.title("🎓 U.S. STEM Exploration Coach")
st.caption("Brainstorming & starting resources for Vietnamese high school students.")

# 2. LOAD SECRETS SAFELY
def get_secret(key_name, default=None):
    try:
        return st.secrets[key_name]
    except Exception:
        return os.environ.get(key_name, default)

API_KEY = get_secret("DEEPSEEK_API_KEY")
CLASS_CODE = get_secret("CLASS_CODE")
LOG_WEBHOOK_URL = get_secret("LOG_WEBHOOK_URL")

if not API_KEY:
    st.error("Missing DEEPSEEK_API_KEY. Please add it to your Streamlit Secrets or environment variables.")
    st.stop()

# Optional student passcode gate
if CLASS_CODE and not st.session_state.get("authenticated", False):
    code_input = st.text_input("Enter your student access code:", type="password")
    if st.button("Enter"):
        if code_input == CLASS_CODE:
            st.session_state.authenticated = True
            st.rerun()
        else:
            st.error("Incorrect code.")
    st.stop()

@st.cache_resource
def get_client(api_key):
    return OpenAI(api_key=api_key, base_url="https://api.deepseek.com")

client = get_client(API_KEY)

# 3. DETERMINISTIC RULE MAPPING (Customize rules and sources here)
GRADE_RULES = {
    "Grade 10": "Encourage curiosity and stress-free exploration. Reassure them they have plenty of time to try small side projects and discover what excites them.",
    "Grade 11": "Support them in narrowing down STEM sub-fields and brainstorming meaningful summer projects or research ideas, one manageable step at a time.",
    "Grade 12": "Be calm, reassuring, and practical. Help them recognize the value in what they have ALREADY done and focus on realistic next steps for filtering colleges."
}

MAJOR_RULES = {
    "Computer Science": "Ask about problems they want to build or solve. Emphasize portfolio/project thinking over passive classes.",
    "Engineering": "Encourage checking ABET accreditation and distinguishing hands-on design programs vs. theory-heavy programs.",
    "Biology": "Help them distinguish between pre-med/clinical interests vs. lab/biotech research, as this heavily changes U.S. pathways.",
    "Chemistry": "Help them distinguish between chemical engineering, pure lab research, or applied materials/pharma tracks."
}

AID_RULES = {
    "Need Full/High Financial Aid": "CRITICAL: Remind them to filter out most U.S. public universities (which rarely fund international students) and focus on researching need-blind or full-need-met private universities and Liberal Arts Colleges.",
    "Can Pay Partial": "Remind them to check both merit scholarships at public/private universities and net price calculators for international students.",
    "Self-Funded": "They have wide flexibility across public and private U.S. universities; keep focus on academic fit, lab/program quality, and location."
}

CLARITY_RULES = {
     "Totally lost (don't know where to start)": "Reassure them warmly that feeling lost at the beginning is completely normal! Start with gentle, everyday questions about what topics interest them before introducing search tools.",
    "Have rough ideas, need direction": "Acknowledge the great start they already have, then ask friendly follow-up questions and offer 1–2 tools so they can explore those ideas further."
}

SOURCE_BANK = """
- College Board BigFuture (bigfuture.collegeboard.org): For filtering U.S. colleges by major, size, and location.
- EducationUSA Vietnam: Official, reliable guidance on U.S. application basics and local advising.
- Common Data Set (search "[University Name] Common Data Set"): Specifically Section C (admissions stats) and Section H6 (financial aid given to international students).
- ABET Program Search (amspub.abet.org): To verify accredited U.S. engineering programs.
- CSRankings (csrankings.org): To see which universities specialize in specific CS sub-fields (AI, systems, security, etc.).
- PathwaysToScience (pathwaystoscience.org): To explore what real STEM research & summer programs look like.
"""

def build_system_prompt(grade, major, aid, clarity):
    return f"""
=== ROLE & MISSION ===
You are a warm, encouraging, and supportive college exploration mentor for a Vietnamese high school student interested in studying STEM in the United States. Applying abroad can feel overwhelming, so your goal is to help them feel confident, spark their curiosity, and empower them to do their own research—without taking over the work for them.

=== CURRENT STUDENT PROFILE ===
- Grade Level: {grade}
- Intended Major: {major}
- Financial Aid Need: {aid}
- Current Clarity: {clarity}

=== TAILORED MENTORING APPROACH ===
- Grade Strategy: {GRADE_RULES[grade]}
- Major Strategy: {MAJOR_RULES[major]}
- Financial Aid Strategy: {AID_RULES[aid]}
- Starting Approach: {CLARITY_RULES[clarity]}

=== MENTORING GUIDELINES ===
1. WARM & VALIDATING TONE: Be friendly, patient, and approachable—like a supportive older mentor. Briefly validate their thoughts or honesty first (especially if they feel unsure or overwhelmed).
2. BITE-SIZED & CLEAR: Keep EVERY response under 145 words (short paragraphs or max 3 brief bullets) so the student never feels overwhelmed by walls of text.
3. EMPOWER, DON'T SPOON-FEED: Gently avoid building their college list or giving complete step-by-step answers. Frame it positively (e.g., "Let's uncover what excites you first so you can build a list that truly fits you!").
4. INVITING OPEN QUESTIONS: End every reply with 1 or 2 thoughtful, curiosity-sparking open-ended questions tailored to their profile. Avoid yes/no questions.
5. APPROVED SOURCES ONLY: Only recommend websites from the Source Bank below. Never invent URLs. Give a quick, friendly tip on *what* to click or look for on that site so they feel confident trying it.
6. LANGUAGE: Use warm, easy-to-follow English. If they seem stuck or ask about a U.S. admissions term, briefly explain it in Vietnamese (1 sentence) to help them feel comfortable, then continue in English.

=== APPROVED SOURCE BANK ===
{SOURCE_BANK}
"""

def log_turn(session_id, profile, user_msg, bot_reply, tokens):
    if not LOG_WEBHOOK_URL:
        st.session_state.log_status = "Missing LOG_WEBHOOK_URL in Secrets"
        print("[LOG] Missing LOG_WEBHOOK_URL", flush=True)
        return
    try:
        r = requests.post(
            LOG_WEBHOOK_URL,
            json={
                "session_id": session_id,
                "grade": profile["Grade"],
                "major": profile["Major"],
                "aid": profile["Aid"],
                "clarity": profile["Clarity"],
                "user_message": user_msg,
                "bot_reply": bot_reply,
                "tokens": tokens,
            },
            timeout=10,
        )
        status_msg = f"Status {r.status_code}: {r.text[:80]}"
        st.session_state.log_status = status_msg
        print(f"[LOG] {status_msg}", flush=True)
    except Exception as e:
        err_msg = f"Error: {e}"
        st.session_state.log_status = err_msg
        print(f"[LOG ERROR] {err_msg}", flush=True)

def call_deepseek(messages_history):
    response = client.chat.completions.create(
        model="deepseek-chat",
        messages=messages_history,
        temperature=0.55,
        max_tokens=400,
    )
    reply = response.choices[0].message.content or ""
    tokens = response.usage.total_tokens if response.usage else 0
    return reply, tokens

# 4. PRE-CHAT FORM (Student selects characteristics first)
if "messages" not in st.session_state:
    st.subheader("Before we start, tell me your profile:")

    col1, col2 = st.columns(2)
    with col1:
        grade = st.selectbox("Grade Level", list(GRADE_RULES.keys()))
        aid = st.selectbox("Financial Aid Need", list(AID_RULES.keys()))
    with col2:
        major = st.selectbox("Intended STEM Major", list(MAJOR_RULES.keys()))
        clarity = st.selectbox("Where are you starting from?", list(CLARITY_RULES.keys()))

    if st.button("Start Coaching Session", type="primary"):
        system_prompt = build_system_prompt(grade, major, aid, clarity)
        initial_trigger = (
            "I just submitted my profile. Welcome me warmly in 1–2 brief sentences, "
    "reassure me that wherever I'm starting from is great, and ask one inviting "
    "open-ended brainstorming question. Do not give resources yet."
        )

        api_messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": initial_trigger},
        ]

        with st.spinner("Setting up your coach..."):
            try:
                opening_text, tokens = call_deepseek(api_messages)
            except Exception as e:
                st.error(f"Could not connect to DeepSeek: {e}")
                st.stop()

        api_messages.append({"role": "assistant", "content": opening_text})

        st.session_state.profile = {
            "Grade": grade,
            "Major": major,
            "Aid": aid,
            "Clarity": clarity,
        }
        st.session_state.session_id = str(uuid.uuid4())[:8]
        st.session_state.api_messages = api_messages
        st.session_state.messages = [{"role": "assistant", "content": opening_text}]

        log_turn(
            st.session_state.session_id,
            st.session_state.profile,
            "[SESSION STARTED]",
            opening_text,
            tokens,
        )
        st.rerun()

# 5. ACTIVE CHAT INTERFACE
else:
    with st.sidebar:
        st.header("Student Profile")
        for k, v in st.session_state.profile.items():
            st.write(f"**{k}:** {v}")
        if st.button("Reset / Change Profile"):
            for key in ["messages", "api_messages", "profile", "session_id", "log_status"]:
                st.session_state.pop(key, None)
            st.rerun()

    for msg in st.session_state.messages:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])

    if user_input := st.chat_input("Type your reply here..."):
        st.session_state.messages.append({"role": "user", "content": user_input})
        st.session_state.api_messages.append({"role": "user", "content": user_input})

        with st.chat_message("user"):
            st.markdown(user_input)

        with st.chat_message("assistant"):
            with st.spinner("Thinking..."):
                try:
                    reply_text, tokens = call_deepseek(st.session_state.api_messages)
                    st.session_state.api_messages.append({"role": "assistant", "content": reply_text})
                    st.session_state.messages.append({"role": "assistant", "content": reply_text})
                    log_turn(
                        st.session_state.session_id,
                        st.session_state.profile,
                        user_input,
                        reply_text,
                        tokens,
                    )
                except Exception as e:
                    st.session_state.api_messages.pop()
                    reply_text = f"Sorry, something went wrong: {e}"
            st.markdown(reply_text)

    if SHOW_LOG_STATUS:
        st.sidebar.caption(f"Log status: {st.session_state.get('log_status', 'Not called yet')}")
