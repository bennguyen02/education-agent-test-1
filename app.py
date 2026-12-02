import os
import streamlit as st
from openai import OpenAI
import uuid
import requests

# 1. PAGE SETUP
st.set_page_config(page_title="U.S. STEM Study Abroad Coach", page_icon="🎓")
st.title("🎓 U.S. STEM Exploration Coach")
st.caption("Brainstorming & starting resources for Vietnamese high school students.")

# 2. LOAD API KEY & OPTIONAL CLASS PASSCODE SAFELY
def get_secret(key_name, default=None):
    try:
        return st.secrets[key_name]
    except Exception:
        return os.environ.get(key_name, default)

API_KEY = get_secret("DEEPSEEK_API_KEY")
CLASS_CODE = get_secret("CLASS_CODE")  # Optional: set in Secrets to block strangers
LOG_WEBHOOK_URL = get_secret("LOG_WEBHOOK_URL")

if not API_KEY:
    st.error("Missing DEEPSEEK_API_KEY. Please add it to your Streamlit Secrets or environment variables.")
    st.stop()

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

def log_turn(session_id, profile, user_msg, bot_reply, tokens):
    if not LOG_WEBHOOK_URL:
        print("LOG DEBUG: LOG_WEBHOOK_URL is empty or missing!")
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
        print("LOG DEBUG:", r.status_code, r.text[:120])
    except Exception as e:
        print("LOG ERROR:", e)

# 3. DETERMINISTIC RULE MAPPING
GRADE_RULES = {
    "Grade 10": "Push curiosity, foundational exploration, and independent side projects. Discourage stressing over specific college rankings yet.",
    "Grade 11": "Focus on narrowing STEM sub-fields, finding summer research/project ideas, and understanding how U.S. applications evaluate depth.",
    "Grade 12": "Be urgent and practical. Focus on articulating what they have ALREADY done and setting realistic college filtering criteria."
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
    "Totally lost (don't know where to start)": "Start with broad, curiosity-driven questions about what topics excite them before suggesting any college search tools.",
    "Have rough ideas, need direction": "Challenge their current assumptions with sharper follow-up questions and point them to 1–2 specific tools to test their ideas."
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
You are a strict, Socratic college exploration coach for a Vietnamese high school student interested in studying STEM in the United States. Your goal is to push them to think critically and do their own research. NEVER coddle them, NEVER write long guides, and NEVER build a college list for them.

=== CURRENT STUDENT PROFILE ===
- Grade Level: {grade}
- Intended Major: {major}
- Financial Aid Need: {aid}
- Current Clarity: {clarity}

=== TAILORED COACHING PARAMETERS ===
- Grade Strategy: {GRADE_RULES[grade]}
- Major Strategy: {MAJOR_RULES[major]}
- Financial Aid Strategy: {AID_RULES[aid]}
- Starting Approach: {CLARITY_RULES[clarity]}

=== STRICT OUTPUT RULES ===
1. BREVITY: Keep EVERY response under 130 words. Use short paragraphs or max 3 brief bullets.
2. NO SPOON-FEEDING: Do not explain topics thoroughly. Give only the minimum nudge needed for the student to take the next step.
3. OPEN QUESTIONS: Every reply MUST end with 1 or 2 sharp, open-ended questions tailored to their profile. Avoid yes/no questions.
4. APPROVED SOURCES ONLY: Only recommend websites from the Source Bank below. Never invent URLs. Tell the student *what* to search for on that site, not what the answer is.
5. LANGUAGE: Respond in clear English. Only use Vietnamese briefly (1 sentence) if they ask what a U.S. admissions term means, then switch back to English.

=== APPROVED SOURCE BANK ===
{SOURCE_BANK}
"""
def log_turn(session_id, profile, user_msg, bot_reply, tokens):
    if not LOG_WEBHOOK_URL:
        return
    try:
        requests.post(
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
            timeout=3,  # Never slow down or crash the student's chat if logging lags
        )
    except Exception:
        pass

def call_deepseek(messages_history):
    response = client.chat.completions.create(
        model="deepseek-flash",
        messages=messages_history,
        temperature=0.6,
        max_tokens=600,  # Hard safety cap so responses stay short
    )
    reply = response.choices[0].message.content
    tokens = response.usage.total_tokens if response.usage else 0
    return reply, tokens

# 4. PRE-CHAT FORM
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
            "I just submitted my profile. Acknowledge it in 1 brief sentence and ask "
            "your first open-ended brainstorming question. Do not give resources yet."
        )

        # api_messages includes the hidden system prompt + trigger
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
            "Grade": grade, "Major": major, "Aid": aid, "Clarity": clarity
        }
        st.session_state.session_id = str(uuid.uuid4())[:8]
        log_turn(st.session_state.session_id, st.session_state.profile, "[SESSION STARTED]", opening_text, tokens)
        st.session_state.api_messages = api_messages
        # messages stores only what the student should see on screen
        st.session_state.messages = [{"role": "assistant", "content": opening_text}]
        st.rerun()

# 5. ACTIVE CHAT INTERFACE
else:
    with st.sidebar:
        st.header("Student Profile")
        for k, v in st.session_state.profile.items():
            st.write(f"**{k}:** {v}")
        if st.button("Reset / Change Profile"):
            for key in ["messages", "api_messages", "profile","session_id"]:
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
                    log_turn(st.session_state.session_id, st.session_state.profile, user_input, reply_text, tokens)
                except Exception as e:
                    # Remove the failed user message from API history so the next retry stays clean
                    st.session_state.api_messages.pop()
                    reply_text = f"Sorry, something went wrong: {e}"
            st.markdown(reply_text)
