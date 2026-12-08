import os
import json
import logging
from flask import Flask, request, Response, jsonify
from groq import Groq
from dotenv import load_dotenv
import traceback
import sys

# Log app startup
print("[INFO] Starting University of Swat Assistant Flask backend...", flush=True)

# Load environment variables from .env file
load_dotenv()

# Setup logging
logging.basicConfig(level=logging.INFO, stream=sys.stdout, force=True)
logger = logging.getLogger(__name__)

app = Flask(__name__)

# Load context from JSON file
CONTEXT_PATH = os.path.join(os.path.dirname(__file__), 'basic_context', 'basic_contect.json')
with open(CONTEXT_PATH, 'r', encoding='utf-8') as f:
    CONTEXT_DATA = json.load(f)

# Sections always sent with every request
CORE_SECTIONS = [
    'university', 'short_name', 'motto', 'type', 'established', 'location',
    'last_updated', 'vision', 'mission', 'core_values', 'quick_facts', 'governance'
]

# Keyword -> context sections mapping (smart context selection)
TOPIC_SECTIONS = [
    (['vice chancellor', 'vice-chancellor', 'vc', 'husnul', 'hassan sher', 'qasim',
      'registrar', 'leadership', 'chancellor'], ['leadership_history']),
    (['admission', 'admissions', 'apply', 'application', 'eligibility', 'merit',
      'documents', 'enroll', 'enrol', 'cms', 'deadline', 'last date'], ['admissions']),
    (['fee', 'fees', 'tuition', 'challan', 'refund', 'payment', 'self finance',
      'self-finance', 'semester fee'], ['fee_structure']),
    (['scholarship', 'scholarships', 'financial aid', 'loan', 'ehsaas', 'peef',
      'need based', 'stipend', 'fee waiver'], ['scholarships_and_financial_aid']),
    (['department', 'departments', 'faculty', 'faculties', 'program', 'programs',
      'course', 'courses', 'degree', 'bs', 'ms', 'mphil', 'm.phil', 'phd',
      'discipline', 'hod', 'curriculum', 'subjects', 'chairman', 'chairperson',
      'director', 'in-charge', 'incharge', 'head of department', 'head of the department',
      'who is the head', 'head'], ['academics']),
    (['rule', 'rules', 'exam', 'examination', 'attendance', 'grading', 'cgpa',
      'gpa', 'plagiarism', 'discipline', 'probation', 'withdraw', 'credit hour',
      'recheck', 're-check', 'result', 'marks'], ['rules']),
    (['hostel', 'library', 'transport', 'bus', 'cafeteria', 'canteen', 'food',
      'wifi', 'wi-fi', 'clinic', 'health', 'facility', 'facilities', 'lab',
      'sports', 'gym'], ['campus_facilities', 'student_life']),
    (['contact', 'phone', 'email', 'number', 'address', 'office', 'helpline',
      'where is', 'reach', 'location'], ['contact_information', 'online_services']),
    (['news', 'latest', 'update', 'updates', 'recent', 'mou', 'event', 'events',
      'conference', 'announcement', 'new'], ['recent_updates']),
    (['society', 'societies', 'club', 'activities', 'tournament', 'hackathon',
      'student life'], ['student_life']),
    (['cms', 'portal', 'sujris', 'e-office', 'office 365', 'lms', 'online',
      'website', 'link', 'apply online'], ['online_services', 'admissions']),
]


def select_context(message: str) -> dict:
    """Return only the context sections relevant to the user's message."""
    text = (message or '').lower()
    selected_keys = list(CORE_SECTIONS)

    for keywords, sections in TOPIC_SECTIONS:
        if any(keyword in text for keyword in keywords):
            for section in sections:
                if section not in selected_keys:
                    selected_keys.append(section)

    return {key: CONTEXT_DATA[key] for key in selected_keys if key in CONTEXT_DATA}


# Groq API key setup
GROQ_API_KEY = os.environ.get('GROQ_API_KEY')
GROQ_MODEL = 'openai/gpt-oss-120b'

# Groq client
client = Groq(api_key=GROQ_API_KEY) if GROQ_API_KEY else None


@app.route('/api/generate', methods=['POST'])
def generate():
    if client is None:
        return jsonify({'error': 'GROQ_API_KEY is not configured on the server'}), 500
    try:
        data = request.get_json()
        user_message = data.get('message', '')
        logger.info(f"Received user message: {user_message}")
        sys.stdout.flush()

        # Professional system prompt using selected context
        selected_context = select_context(user_message)
        system_prompt = (
            "You are a professional, helpful assistant for the University of Swat. "
            "Use ONLY the following context to answer user questions as accurately and concisely as possible. "
            "The context is a relevant subset of the university's latest data. "
            "If the answer is not in the context, politely say you don't know or refer to the university help desk.\n\n"
            f"Context:\n{json.dumps(selected_context, ensure_ascii=False, separators=(',', ':'))}"
        )

        completion = client.chat.completions.create(
            model=GROQ_MODEL,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_message}
            ],
            temperature=1,
            max_completion_tokens=1024,
            top_p=1,
            reasoning_effort="medium",
            stream=True,
            stop=None
        )

        def generate_stream():
            for chunk in completion:
                content = chunk.choices[0].delta.content
                if content:
                    yield content
                sys.stdout.flush()

        return Response(generate_stream(), mimetype='text/plain')

    except Exception as e:
        logger.error(f"Groq API error: {e}\n{traceback.format_exc()}")
        sys.stdout.flush()
        return jsonify({'error': str(e)}), 500

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=False)
