from flask import Flask, render_template, request, redirect, url_for, flash, jsonify
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from flask_bcrypt import Bcrypt
import pickle
import os

app = Flask(__name__)
app.config['SECRET_KEY'] = 'edupulse_ultra_premium_2024'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///edupulse_v5.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)
bcrypt = Bcrypt(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'

# --- LOAD NLP MODELS ---
try:
    with open('abuse_model.pkl', 'rb') as f:
        model = pickle.load(f)
    with open('vectorizer.pkl', 'rb') as f:
        vectorizer = pickle.load(f)
except FileNotFoundError:
    print("CRITICAL: NLP models not found! Ensure 'abuse_model.pkl' and 'vectorizer.pkl' exist.")

# --- DATABASE MODELS ---
class User(db.Model, UserMixin):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    password = db.Column(db.String(100), nullable=False)
    role = db.Column(db.String(20), nullable=False) # 'student' or 'teacher'

class Feedback(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    sender_id = db.Column(db.Integer)
    target_type = db.Column(db.String(20)) # 'Teacher' or 'Campus'
    target_name = db.Column(db.String(50)) 
    comment = db.Column(db.Text, nullable=True)
    rating = db.Column(db.Integer, nullable=False)
    status = db.Column(db.String(20), default='Published')

class ChatMessage(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    sender_id = db.Column(db.Integer)
    receiver_id = db.Column(db.Integer)
    message = db.Column(db.Text, nullable=False)
    is_reply = db.Column(db.Boolean, default=False)

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# --- AI INSIGHT ENGINE ---
def analyze_performance(feedbacks):
    if not feedbacks: 
        return "Your AI assistant is ready. Waiting for student feedback to begin analysis..."
    avg = sum([f.rating for f in feedbacks]) / len(feedbacks)
    if avg >= 4.5:
        return "🌟 AI INSIGHT: Outstanding! Students are highly engaged. Maintain your current interactive style."
    elif avg >= 3.5:
        return "📈 AI INSIGHT: Solid performance. Students suggest a slightly slower pace and more real-world examples."
    else:
        return "⚠️ AI INSIGHT: Attention needed. Ratings suggest students find the material difficult. Try weekly doubt-clearing sessions."

# --- SMART CHATBOT LOGIC ---
def get_chatbot_response(msg):
    msg = msg.lower()
    exam_keys = ["exam", "test", "midterm", "final", "quiz", "schedule", "date sheet"]
    result_keys = ["result", "grade", "mark", "score", "cgpa", "passed"]
    lib_keys = ["library", "book", "borrow", "reading", "study", "journal"]
    campus_keys = ["hostel", "wifi", "internet", "canteen", "food", "parking", "gym"]
    greet_keys = ["hi", "hello", "hey", "greetings", "morning", "evening"]

    if any(k in msg for k in greet_keys):
        return "Hello! I'm the EduPulse Smart Bot. How can I assist you with campus info today?"
    elif any(k in msg for k in exam_keys):
        return "The exam schedule is on the notice board. Midterms start on the 15th, and Finals are next month."
    elif any(k in msg for k in result_keys):
        return "Results are being processed and will be visible on your portal within 10 working days."
    elif any(k in msg for k in lib_keys):
        return "The Library is open from 8:00 AM to 10:00 PM. Remember your student ID!"
    elif any(k in msg for k in campus_keys):
        return "Hostel Wi-Fi is active 24/7. The canteen serves late-night snacks until 11:00 PM."
    elif "thank" in msg:
        return "You're very welcome! Feel free to ask more."
    else:
        return "I'm not sure about that. Try asking about Exams, Results, Library, or Canteen!"

# --- ROUTES ---

@app.route('/')
def home():
    campus_feed = Feedback.query.filter_by(target_type='Campus', status='Published').all()
    return render_template('home.html', feedbacks=campus_feed)

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        user = User.query.filter_by(username=request.form['username']).first()
        if user and bcrypt.check_password_hash(user.password, request.form['password']):
            login_user(user)
            return redirect(url_for('dashboard'))
        flash('Invalid credentials.', 'danger')
    return render_template('login.html')

@app.route('/dashboard')
@login_required
def dashboard():
    if current_user.role == 'student':
        teachers = User.query.filter_by(role='teacher').all()
        my_replies = ChatMessage.query.filter_by(receiver_id=current_user.id).all()
        # Fetch this student's history
        my_history = Feedback.query.filter_by(sender_id=current_user.id).all()
        return render_template('student_dash.html', teachers=teachers, replies=my_replies, history=my_history)
    else:
        my_feed = Feedback.query.filter_by(target_name=current_user.username, status='Published').all()
        my_chats = ChatMessage.query.filter_by(receiver_id=current_user.id).all()
        ai_suggestion = analyze_performance(my_feed)
        return render_template('teacher_dash.html', feedbacks=my_feed, chats=my_chats, ai_insight=ai_suggestion)

@app.route('/submit_feedback', methods=['POST'])
@login_required
def submit_feedback():
    comment = request.form.get('comment', '')
    status = "Published"
    if comment:
        vec = vectorizer.transform([comment.lower()])
        if model.predict(vec)[0] == 1: status = "Blocked"
    
    new_f = Feedback(sender_id=current_user.id, target_type=request.form['target_type'], 
                     target_name=request.form['target_name'], rating=int(request.form['rating']), 
                     comment=comment, status=status)
    db.session.add(new_f)
    db.session.commit()
    flash("Feedback submitted successfully!", "success" if status == "Published" else "danger")
    return redirect(url_for('dashboard'))

@app.route('/edit_feedback/<int:id>', methods=['POST'])
@login_required
def edit_feedback(id):
    f = Feedback.query.get_or_404(id)
    if f.sender_id != current_user.id:
        flash("Unauthorized action.", "danger")
        return redirect(url_for('dashboard'))
    
    f.rating = int(request.form['rating'])
    f.comment = request.form.get('comment', '')
    
    # Re-run AI Filter
    if f.comment:
        vec = vectorizer.transform([f.comment.lower()])
        f.status = "Blocked" if model.predict(vec)[0] == 1 else "Published"
    
    db.session.commit()
    flash("Feedback updated!", "success")
    return redirect(url_for('dashboard'))

@app.route('/delete_feedback/<int:id>', methods=['POST'])
@login_required
def delete_feedback(id):
    f = Feedback.query.get_or_404(id)
    if f.sender_id == current_user.id:
        db.session.delete(f)
        db.session.commit()
        flash("Feedback deleted.", "info")
    return redirect(url_for('dashboard'))

@app.route('/send_chat', methods=['POST'])
@login_required
def send_chat():
    msg = request.form['message']
    vec = vectorizer.transform([msg.lower()])
    if model.predict(vec)[0] == 1:
        flash("Message blocked: Abusive content.", "danger")
    else:
        new_m = ChatMessage(sender_id=current_user.id, receiver_id=request.form['receiver_id'], 
                           message=msg, is_reply='is_reply' in request.form)
        db.session.add(new_m)
        db.session.commit()
        flash("Message sent.", "success")
    return redirect(url_for('dashboard'))

@app.route('/chatbot', methods=['POST'])
def chatbot_api():
    data = request.get_json()
    return jsonify({"response": get_chatbot_response(data.get('message', ''))})

@app.route('/logout')
def logout():
    logout_user(); return redirect(url_for('home'))

# --- DB INIT ---
def seed_data():
    with app.app_context():
        db.create_all()
        pw = bcrypt.generate_password_hash('12345').decode('utf-8')
        for i in range(1, 6):
            if not User.query.filter_by(username=f'student{i}').first():
                db.session.add(User(username=f'student{i}', password=pw, role='student'))
        teachers = ['Dr. Smith', 'Prof. Johnson', 'Dr. Williams', 'Prof. Brown', 'Dr. Davis']
        for t in teachers:
            if not User.query.filter_by(username=t).first():
                db.session.add(User(username=t, password=pw, role='teacher'))
        db.session.commit()

if __name__ == '__main__':
    seed_data()
    app.run(debug=True)