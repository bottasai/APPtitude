import html
import logging
import os
import random
import time
from typing import Dict

import google.generativeai as genai
import requests
import streamlit as st
import streamlit.components.v1 as components
from dotenv import load_dotenv

from quiz import (QUESTION_TYPES, answers_match, generate_fallback_question,
                  parse_question, parse_verdict)

logger = logging.getLogger(__name__)

# Load environment variables from .env file
load_dotenv()

# Get API keys from environment variables; one is enough
XAI_API_KEY = os.getenv('XAI_API_KEY')
GEMINI_API_KEY = os.getenv('GEMINI_API_KEY')

# Providers retire models regularly, so the names can be changed without a code edit
XAI_MODEL = os.getenv('XAI_MODEL') or 'grok-4.3'
GEMINI_MODEL = os.getenv('GEMINI_MODEL') or 'gemini-3.8-flash'

XAI_BASE_URL = "https://api.x.ai/v1"
REQUEST_TIMEOUT = 60  # seconds

XAI_LABEL = "X.AI (Grok)"
GEMINI_LABEL = "Google Gemini"
LLM_OPTIONS = [label for label, key in ((XAI_LABEL, XAI_API_KEY), (GEMINI_LABEL, GEMINI_API_KEY)) if key]

if not LLM_OPTIONS:
    st.error("No API key found. Set XAI_API_KEY or GEMINI_API_KEY in your .env file.")
    st.stop()

if GEMINI_API_KEY:
    genai.configure(api_key=GEMINI_API_KEY)


def ask_llm(system: str, prompt: str, temperature: float) -> str:
    """Send a prompt to the selected LLM and return its text reply"""
    if st.session_state.llm_choice == XAI_LABEL:
        response = requests.post(
            f"{XAI_BASE_URL}/chat/completions",
            headers={"Authorization": f"Bearer {XAI_API_KEY}"},
            json={
                "model": XAI_MODEL,
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": prompt}
                ],
                "temperature": temperature
            },
            timeout=REQUEST_TIMEOUT
        )
        response.raise_for_status()
        return response.json()['choices'][0]['message']['content']

    model = genai.GenerativeModel(GEMINI_MODEL, system_instruction=system)
    return model.generate_content(
        prompt,
        generation_config={"temperature": temperature},
        request_options={"timeout": REQUEST_TIMEOUT}
    ).text


def generate_question(level: int, question_type: str) -> Dict[str, str]:
    """Generate a question with the selected LLM, or locally if that fails"""
    if question_type == "Random":
        question_type = random.choice(QUESTION_TYPES)
    try:
        return parse_question(ask_llm(
            "You are APPtitude, an intelligent math teacher. Generate mental math questions related to Quantitative Aptitude. Make sure the question is suitable for the given difficulty level (1-5).",
            f"Generate a mental math question of type {question_type} for difficulty level {level} (1=easiest, 5=hardest). Return ONLY a valid JSON object with exactly these fields, in plain text without LaTeX: question (string), answer (string with just the number), and explanation (string). Example: {{\"question\": \"What is 2+2?\", \"answer\": \"4\", \"explanation\": \"Adding 2 and 2 equals 4\"}}",
            temperature=0.7
        ))
    except Exception:
        logger.exception("Question generation failed with %s", st.session_state.llm_choice)
        st.session_state.notice = f"{st.session_state.llm_choice} is unavailable right now, so this is a built-in question."
        return generate_fallback_question(level, question_type)


def check_answer(user_answer: str, question: str, correct_answer: str) -> bool:
    """Check the answer locally first; ask the LLM only when the two differ"""
    if answers_match(user_answer, correct_answer):
        return True
    try:
        verdict = parse_verdict(ask_llm(
            "You are a precise math validator. Your task is to compare two answers and determine if they are equivalent, considering different formats and representations. Respond with ONLY 'true' or 'false'.",
            f"Question: {question}\nUser answer: {user_answer}\nCorrect answer: {correct_answer}\n\nAre these answers equivalent? Respond with ONLY 'true' or 'false'.",
            temperature=0.1
        ))
        return verdict is True
    except Exception:
        logger.exception("Answer validation failed with %s", st.session_state.llm_choice)
        return False


def as_html(text: str) -> str:
    """Make LLM text safe to place inside an HTML block"""
    return html.escape(text).replace("\n", "<br>")


def format_time(seconds: int) -> str:
    return f"{seconds // 60:02d}:{seconds % 60:02d}"


def show_timer(elapsed: int) -> None:
    """Timer that ticks in the browser, continuing from the server's elapsed time"""
    components.html(f"""
        <div style="font: 500 1.25rem 'SF Mono', 'Roboto Mono', monospace; color: #2563eb;
                    background: rgba(37, 99, 235, 0.1); border-radius: 0.5rem;
                    padding: 0.75rem; text-align: center;">
            ⏱️ Time Elapsed: <span id="time">{format_time(elapsed)}</span>
        </div>
        <script>
            const started = Date.now() - {elapsed} * 1000;
            const pad = n => String(n).padStart(2, "0");
            setInterval(() => {{
                const s = Math.floor((Date.now() - started) / 1000);
                document.getElementById("time").textContent = pad(Math.floor(s / 60)) + ":" + pad(s % 60);
            }}, 250);
        </script>
    """, height=70)


# Initialize session state
DEFAULTS = {
    'current_question': None,
    'score': 0,
    'total_questions': 0,
    'result': None,  # outcome of the submitted answer, None while unanswered
    'timer_start': None,
    'question_number': 0,
    'notice': None,
    'difficulty': 1,
    'question_type': "Random",
    'llm_choice': LLM_OPTIONS[0],
}
for name, default in DEFAULTS.items():
    if name not in st.session_state:
        st.session_state[name] = default

# Modern CSS styling with subtle colors
st.markdown("""
    <style>
    /* Subtle color palette and variables */
    :root {
        --primary-color: #2563eb;
        --primary-light: #60a5fa;
        --primary-dark: #1e40af;
        --success-color: #059669;
        --error-color: #dc2626;
        --background-color: #f8fafc;
        --card-background: #ffffff;
        --text-primary: #1e293b;
        --text-secondary: #64748b;
        --border-radius: 0.5rem;
        --transition: all 0.2s ease;
    }

    /* Global styles */
    .main {
        padding: 2rem;
        background: var(--background-color);
        color: var(--text-primary) !important;
        max-width: 1200px;
        margin: 0 auto;
    }

    /* Header styling */
    .app-header {
        text-align: center;
        padding: 1.5rem;
        background: white;
        border-radius: var(--border-radius);
        margin-bottom: 2rem;
        box-shadow: 0 1px 3px rgba(0, 0, 0, 0.1);
    }

    .app-header h1 {
        color: var(--primary-color) !important;
        font-size: 2rem !important;
        font-weight: 600 !important;
        margin-bottom: 0.5rem !important;
    }

    .app-header p {
        color: var(--text-secondary) !important;
        font-size: 1.1rem !important;
        font-weight: 400;
    }

    /* Card styling */
    .question-card {
        background: var(--card-background);
        padding: 1.5rem;
        border-radius: var(--border-radius);
        box-shadow: 0 1px 3px rgba(0, 0, 0, 0.1);
        margin: 1rem 0;
        border: 1px solid rgba(0, 0, 0, 0.05);
    }

    .question-card h3 {
        color: var(--text-primary) !important;
        font-size: 1.25rem !important;
        font-weight: 600 !important;
        margin-bottom: 1rem !important;
    }

    .question-card p {
        color: var(--text-secondary) !important;
        font-size: 1.1rem !important;
        line-height: 1.6 !important;
    }

    /* Button styling */
    .stButton > button,
    [data-testid="stFormSubmitButton"] > button {
        width: 100%;
        padding: 0.75rem 1.5rem !important;
        font-size: 1rem !important;
        font-weight: 500 !important;
        color: white !important;
        background: var(--primary-color) !important;
        border: none !important;
        border-radius: var(--border-radius) !important;
        transition: var(--transition) !important;
    }

    .stButton > button:hover,
    [data-testid="stFormSubmitButton"] > button:hover {
        background: var(--primary-dark) !important;
        transform: translateY(-1px);
    }

    /* Select box styling */
    .stSelectbox {
        margin-bottom: 1rem;
    }

    .stSelectbox > div > div {
        background: white !important;
        border-radius: var(--border-radius) !important;
        border: 1px solid rgba(0, 0, 0, 0.1) !important;
    }

    .stSelectbox > div > div > div {
        color: var(--text-primary) !important;
        background: white !important;
        font-size: 1rem !important;
        font-weight: 500 !important;
    }

    .stSelectbox > div > div[data-baseweb="select"] > div {
        background: white !important;
        color: var(--text-primary) !important;
    }

    .stSelectbox > div > div[data-baseweb="select"] > div > div {
        color: var(--text-primary) !important;
    }

    .stSelectbox > div > div[data-baseweb="popover"] > div {
        background: white !important;
        border: 1px solid rgba(0, 0, 0, 0.1) !important;
        box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.1), 0 2px 4px -1px rgba(0, 0, 0, 0.06) !important;
    }

    .stSelectbox > div > div[data-baseweb="popover"] > div > ul > li {
        background: white !important;
        color: var(--text-primary) !important;
    }

    .stSelectbox > div > div[data-baseweb="popover"] > div > ul > li:hover {
        background: var(--background-color) !important;
    }

    .stSelectbox > div > div[data-baseweb="popover"] > div > ul > li[aria-selected="true"] {
        background: var(--primary-color) !important;
        color: white !important;
    }

    /* Mobile-specific select box styling */
    @media (max-width: 768px) {
        .stSelectbox {
            margin-bottom: 0.75rem;
        }

        .stSelectbox > div > div {
            background: white !important;
            border: 1px solid rgba(0, 0, 0, 0.15) !important;
        }

        .stSelectbox > div > div > div {
            font-size: 0.9rem !important;
            padding: 0.5rem !important;
        }

        /* Ensure selected option is visible */
        .stSelectbox > div > div[data-baseweb="select"] > div {
            background: white !important;
            color: var(--text-primary) !important;
            font-weight: 500 !important;
        }

        /* Style dropdown options */
        .stSelectbox > div > div[data-baseweb="popover"] {
            margin-top: 0.25rem !important;
        }

        .stSelectbox > div > div[data-baseweb="popover"] > div {
            border-radius: var(--border-radius) !important;
            box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.1), 0 2px 4px -1px rgba(0, 0, 0, 0.06) !important;
        }

        .stSelectbox > div > div[data-baseweb="popover"] > div > ul > li {
            padding: 0.75rem !important;
            font-size: 0.9rem !important;
        }
    }

    /* Input field styling */
    .stTextInput > div > div > input {
        border-radius: var(--border-radius) !important;
        border: 1px solid rgba(0, 0, 0, 0.1) !important;
        padding: 0.75rem !important;
        font-size: 1rem !important;
    }

    .stTextInput > div > div > input:focus {
        border-color: var(--primary-color) !important;
        box-shadow: 0 0 0 2px rgba(37, 99, 235, 0.2) !important;
    }

    /* Success/Error message styling */
    .element-container:has(div[data-testid="stMarkdownContainer"]:has(div[class*="stAlert"][data-baseweb="notification"][kind="success"])) {
        background: #f0fdf4 !important;
        padding: 1rem !important;
        border-radius: var(--border-radius) !important;
        border: 1px solid #bbf7d0 !important;
    }

    .element-container:has(div[data-testid="stMarkdownContainer"]:has(div[class*="stAlert"][data-baseweb="notification"][kind="error"])) {
        background: #fef2f2 !important;
        padding: 1rem !important;
        border-radius: var(--border-radius) !important;
        border: 1px solid #fecaca !important;
    }

    /* Score display */
    .score-display {
        background: white;
        color: var(--text-primary) !important;
        padding: 1rem;
        border-radius: var(--border-radius);
        text-align: center;
        font-size: 1.1rem !important;
        font-weight: 500;
        margin: 1rem 0;
        border: 1px solid rgba(0, 0, 0, 0.05);
    }

    /* Mobile responsiveness */
    @media (max-width: 768px) {
        .main {
            padding: 1rem;
        }

        .app-header {
            padding: 1rem;
        }

        .app-header h1 {
            font-size: 1.5rem !important;
        }

        .app-header p {
            font-size: 1rem !important;
        }

        .question-card {
            padding: 1rem;
        }

        .question-card h3 {
            font-size: 1.1rem !important;
        }

        .question-card p {
            font-size: 1rem !important;
        }

        .stButton > button,
    [data-testid="stFormSubmitButton"] > button {
            padding: 0.6rem 1rem !important;
            font-size: 0.9rem !important;
        }
    }

    /* Hide Streamlit branding */
    #MainMenu {visibility: hidden;}
    footer {visibility: hidden;}
    </style>
    """, unsafe_allow_html=True)

# Updated header with subtle design
st.markdown("""
    <div class='app-header'>
        <h1>APPtitude</h1>
        <p>Master Quantitative Skills with Interactive Practice</p>
    </div>
""", unsafe_allow_html=True)


def clear_question():
    """Drop the current question, e.g. because the settings changed"""
    st.session_state.current_question = None
    st.session_state.result = None
    st.session_state.timer_start = None
    st.session_state.notice = None


def next_question():
    clear_question()
    st.session_state.current_question = generate_question(
        st.session_state.difficulty, st.session_state.question_type)
    st.session_state.timer_start = time.time()
    st.session_state.question_number += 1


def reset_progress():
    clear_question()
    st.session_state.score = 0
    st.session_state.total_questions = 0


# Level selection dropdown, question type selection, and LLM selection
col1, col2, col3 = st.columns(3)

with col1:
    st.selectbox(
        "Select Difficulty Level",
        options=[1, 2, 3, 4, 5],
        format_func=lambda x: f"Level {x}",
        key="difficulty",
        on_change=clear_question
    )

with col2:
    st.selectbox(
        "Select Question Type",
        options=["Random"] + QUESTION_TYPES,
        key="question_type",
        on_change=clear_question
    )

with col3:
    st.selectbox(
        "Select AI Model",
        options=LLM_OPTIONS,
        key="llm_choice",
        on_change=clear_question
    )

# Main content area
st.markdown("---")

current = st.session_state.current_question

if not current:
    st.button("Start Practice", type="primary", on_click=next_question)
else:
    if st.session_state.notice:
        st.warning(st.session_state.notice)

    if not st.session_state.result:
        show_timer(int(time.time() - st.session_state.timer_start))

    st.markdown(f"""
        <div class='question-card'>
            <h3>Question</h3>
            <p>{as_html(current["question"])}</p>
        </div>
    """, unsafe_allow_html=True)

    if not st.session_state.result:
        # A form lets Enter submit; the key changes so each question starts empty
        with st.form(f"answer_form_{st.session_state.question_number}", border=False):
            user_answer = st.text_input(
                "Enter your answer:",
                help="Type your answer and press Enter or click Submit"
            )
            _, middle, _ = st.columns([1, 2, 1])
            submitted = middle.form_submit_button("Submit Answer", type="primary", use_container_width=True)

        if submitted and not user_answer.strip():
            st.warning("Please enter an answer first.")
        elif submitted:
            final_time = int(time.time() - st.session_state.timer_start)
            is_correct = check_answer(user_answer, current["question"], current["answer"])
            st.session_state.result = {"correct": is_correct, "time": final_time}
            st.session_state.total_questions += 1
            st.session_state.score += int(is_correct)
            st.rerun()
    else:
        result = st.session_state.result
        if result["correct"]:
            st.success(f"🎉 Excellent! Your answer is correct! Time: {format_time(result['time'])}")
        else:
            # Escape $ so that amounts are not rendered as LaTeX
            answer = current["answer"].replace("$", "\\$")
            st.error(f"📝 Not quite right. Answer: {answer}. Time: {format_time(result['time'])}")

        st.markdown(f"""
            <div class='explanation-card'>
                <h3>Explanation</h3>
                <p>{as_html(current["explanation"])}</p>
            </div>
        """, unsafe_allow_html=True)

        _, middle, _ = st.columns([1, 2, 1])
        middle.button("Next Question", type="primary", use_container_width=True, on_click=next_question)

# Sidebar with statistics
st.sidebar.markdown("### Your Progress")
if st.session_state.total_questions > 0:
    # Calculate statistics
    accuracy = (st.session_state.score / st.session_state.total_questions) * 100
    
    # Display metrics
    col1, col2 = st.sidebar.columns(2)
    col1.metric("Total Questions", st.session_state.total_questions)
    col2.metric("Correct Answers", st.session_state.score)
    
    # Progress bar
    st.sidebar.markdown("### Accuracy")
    st.sidebar.progress(st.session_state.score / st.session_state.total_questions)
    st.sidebar.markdown(f"**{accuracy:.1f}%**")
    
    # Performance rating
    if accuracy >= 90:
        performance = "🌟 Outstanding!"
    elif accuracy >= 75:
        performance = "🎯 Very Good!"
    elif accuracy >= 60:
        performance = "👍 Good Progress"
    else:
        performance = "💪 Keep Practicing"
    
    st.sidebar.markdown(f"### Performance Rating\n{performance}")

st.sidebar.button("Reset Progress", type="secondary", on_click=reset_progress)

# Tips section in sidebar
st.sidebar.markdown("""
    ### Quick Tips
    - Read each question carefully
    - Use paper for complex calculations
    - Practice regularly for better results
    - Review explanations to learn from mistakes
""")
