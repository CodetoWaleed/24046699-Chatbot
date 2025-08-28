from flask import Flask, request, jsonify
from flask_cors import CORS
import os
import uuid
import re
import logging, traceback
from dotenv import load_dotenv

# OpenAI (server-side only)
from openai import OpenAI

from models import db, User, Message, Feedback

# Load .env file
load_dotenv()

# Initialize App
app = Flask(__name__)

# --- OpenAI config ---
OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY")
OPENAI_MODEL = os.environ.get("OPENAI_MODEL", "gpt-4o-mini")
client = OpenAI(api_key=OPENAI_API_KEY)

SECRET_KEY = os.environ.get("SECRET_KEY", "dev-fallback-key")

# --- Database config ---
# Keep your Postgres default; uncomment the sqlite line below if you want local fallback.
app.config['SQLALCHEMY_DATABASE_URI'] = os.environ.get(
    'DATABASE_URL',
    'postgresql://postgres:12345678@localhost:5432/chatbot'
)
# app.config['SQLALCHEMY_DATABASE_URI'] = os.environ.get('DATABASE_URL', 'sqlite:///chatbot.db')  # <- optional local dev
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['SECRET_KEY'] = SECRET_KEY

# Initialize database
db.init_app(app)

# Enable CORS (allow common dev ports)
CORS(app, resources={r"/*": {
    "origins": [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    "supports_credentials": True,
    "allow_headers": ["Content-Type", "Authorization"]
}})

# --- Crisis Detection (expanded & regex-based) ---
CRISIS_KEYWORDS = [
    'suicide', 'suicidal', 'kill myself', 'end it all',
    'want to die', 'hurt myself', 'end my life', 'take my life',
    'self harm', 'self-harm'
]
_CRISIS_REGEX = re.compile(
    r'\b('
    r'suicide|suicidal|kill\s+myself|end\s+it\s+all|want\s+to\s+die|hurt\s+myself|'
    r'end\s+my\s+life|take\s+my\s+life|self[\s-]?harm'
    r')\b', flags=re.IGNORECASE
)

def generate_session_id():
    """Generates a unique anonymous session ID."""
    return str(uuid.uuid4())

def detect_crisis(user_message: str) -> bool:
    """Detect crisis language using robust regex with common variants."""
    if not user_message:
        return False
    msg = " ".join(user_message.strip().split())
    return bool(_CRISIS_REGEX.search(msg))

def get_llm_response(user_message, conversation_history):
    try:
        system_prompt = (
            "You are a compassionate mental health support assistant. Your role is to provide empathetic "
            "listening, emotional support, and helpful guidance. You should be warm, understanding, and "
            "non-judgmental. Avoid giving specific medical advice or diagnosing conditions. If someone appears "
            "to be in crisis, encourage them to seek professional help immediately."
        )

        # Convert conversation history to Chat API format
        messages = [{"role": "system", "content": system_prompt}]
        for msg in conversation_history[-10:]:
            role = "assistant" if msg["role"] == "assistant" else "user"
            messages.append({"role": role, "content": msg["content"]})
        messages.append({"role": "user", "content": user_message})

        # OpenAI call
        resp = client.chat.completions.create(
            model=OPENAI_MODEL,
            messages=messages
        )

        reply = (resp.choices[0].message.content or "").strip()
        print(f"LLM Response: {reply}")
        return reply or "I'm here to listen and support you. How are you feeling today?"

    except Exception as e:
        print(f"LLM API Error: {e}")
        return "I'm experiencing technical difficulties. Please try again."

# Global JSON error handler (helps you see the real error in the Network tab)
@app.errorhandler(Exception)
def handle_exception(e):
    db.session.rollback()
    tb = traceback.format_exc()
    logging.error("Unhandled error: %s", e, exc_info=True)
    return jsonify({"status": "error", "message": str(e), "trace": tb[:2000]}), 500

@app.route('/start_session', methods=['POST'])
def start_session():
    """Initializes a new anonymous chat session."""
    session_id = generate_session_id()
    try:
        new_user = User()
        new_user.session_id = session_id
        db.session.add(new_user)
        db.session.commit()
        return jsonify({'session_id': session_id})
    except Exception as e:
        db.session.rollback()
        print(f"Session creation error: {str(e)}")
        return jsonify({'error': 'Failed to create session'}), 500

@app.route('/chat', methods=['POST'])
def chat():
    """Main endpoint for sending and receiving messages."""
    data = request.get_json(silent=True) or {}
    user_message = (data.get('message') or "").strip()
    session_id = (data.get('session_id') or "").strip()

    if not user_message or not session_id:
        return jsonify({'error': 'Missing message or session_id'}), 400

    # Get user
    user = User.query.filter_by(session_id=session_id).first()
    if not user:
        return jsonify({'error': 'Invalid session ID'}), 400

    # Conversation history
    db_messages = Message.query.filter_by(user_id=user.id).order_by(Message.timestamp).all()
    conversation_history = [{'role': msg.role, 'content': msg.content} for msg in db_messages]

    # 1) Crisis handling first
    if detect_crisis(user_message):
        crisis_response = (
            "It sounds like you're going through an incredibly difficult time. "
            "If you're having thoughts of harming yourself, please reach out to a crisis helpline immediately. "
            "In the US, call or text 988 (Suicide & Crisis Lifeline, 24/7). "
            "In the UK, call 116 123 (Samaritans, free 24/7) or 0800 689 5652 (National Suicide Prevention Helpline). "
            "If you're outside these regions, contact your local emergency number or a trusted professional. "
            "You matter, and help is available."
        )

        try:
            user_db_message = Message(
                content=user_message, role='user', user_id=user.id, crisis_detected=True
            )
            db.session.add(user_db_message)

            # ✅ correct field name and casing
            assistant_db_message = Message(
                content=crisis_response, role='assistant', user_id=user.id, crisis_detected=True
            )
            db.session.add(assistant_db_message)
            db.session.commit()
        except Exception:
            db.session.rollback()
            raise

        return jsonify({'response': crisis_response, 'crisis_detected': True})

    # 2) Normal LLM flow
    llm_response = get_llm_response(user_message, conversation_history)

    try:
        user_db_message = Message(
            content=user_message, role='user', user_id=user.id, crisis_detected=False
        )
        db.session.add(user_db_message)

        assistant_db_message = Message(
            content=llm_response, role='assistant', user_id=user.id, crisis_detected=False
        )
        db.session.add(assistant_db_message)

        db.session.commit()
    except Exception:
        db.session.rollback()
        raise

    return jsonify({'response': llm_response, 'crisis_detected': False})

@app.route('/feedback', methods=['POST'])
def submit_feedback():
    """Endpoint to collect user feedback on the conversation."""
    data = request.get_json(silent=True) or {}
    session_id = data.get('session_id')
    feedback_text = data.get('feedback')
    rating = data.get('usability_rating')

    if not all([session_id, feedback_text, rating]):
        return jsonify({'status': 'error', 'message': 'Missing required fields'}), 400

    user = User.query.filter_by(session_id=session_id).first()
    if not user:
        return jsonify({'status': 'error', 'message': 'Invalid session ID'}), 400

    try:
        new_feedback = Feedback(session_id=session_id, rating=rating, feedback_text=feedback_text)
        db.session.add(new_feedback)
        db.session.commit()
        return jsonify({'status': 'success'})
    except Exception as e:
        db.session.rollback()
        print(f"Feedback submission error: {str(e)}")
        return jsonify({'status': 'error', 'message': 'Failed to save feedback'}), 500

@app.route('/history/<session_id>', methods=['GET'])
def get_chat_history(session_id):
    """Retrieve chat history for a session."""
    user = User.query.filter_by(session_id=session_id).first()
    if not user:
        return jsonify({'error': 'Invalid session ID'}), 400

    messages = Message.query.filter_by(user_id=user.id).order_by(Message.timestamp).all()
    message_list = [msg.to_dict() for msg in messages]

    return jsonify({
        'session_id': session_id,
        'messages': message_list
    })

# Create tables when app starts
with app.app_context():
    db.create_all()

if __name__ == '__main__':
    # Set debug=True while developing to see errors instantly in console
    app.run(debug=True, port=5000)
