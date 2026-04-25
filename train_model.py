import pandas as pd
import random
import re
import pickle
import nltk
import os
from faker import Faker
from sklearn.model_selection import train_test_split
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression

# Setup
nltk.download('stopwords')
from nltk.corpus import stopwords
stop_words = set(stopwords.words('english'))
fake = Faker()

def clean_text(text):
    text = str(text).lower()
    text = re.sub(r'[^a-zA-Z\s]', '', text)
    tokens = text.split()
    tokens = [w for w in tokens if w not in stop_words]
    return " ".join(tokens)

# 1. Generate Synthetic Data
print("Generating 500 records...")
subjects = ['Data Structures', 'Machine Learning', 'Thermodynamics', 'Calculus']
faculty_names = ['Dr. Smith', 'Prof. Johnson', 'Dr. Williams', 'Prof. Brown', 'Dr. Davis']
pos_comments = ["Great teaching style", "Very clear explanations", "Always available", "Very helpful"]
neg_comments = ["Too fast in class", "Hard to understand", "Strict grading", "Needs more examples"]
abusive_comments = ["You are an idiot", "I hate this teacher", "Useless rubbish", "Terrible person"]

data = []
for i in range(500):
    f_id = random.randint(101, 105)
    rand_val = random.random()
    if rand_val < 0.12: # 12% Abusive
        comment, is_abusive = random.choice(abusive_comments), 1
    elif rand_val < 0.50:
        comment, is_abusive = random.choice(pos_comments), 0
    else:
        comment, is_abusive = random.choice(neg_comments), 0
            
    data.append({
        'faculty_name': faculty_names[f_id - 101],
        'subject': random.choice(subjects),
        'comment': comment,
        'is_abusive': is_abusive,
        'overall_rating': random.randint(1, 5)
    })

df = pd.DataFrame(data)
df.to_csv('faculty_feedback.csv', index=False)

# 2. Train NLP Model
print("Training AI Abuse Filter...")
df['cleaned'] = df['comment'].apply(clean_text)
vectorizer = TfidfVectorizer()
X = vectorizer.fit_transform(df['cleaned'])
y = df['is_abusive']

model = LogisticRegression()
model.fit(X, y)

# 3. Save files for the Web App
with open('abuse_model.pkl', 'wb') as f: pickle.dump(model, f)
with open('vectorizer.pkl', 'wb') as f: pickle.dump(vectorizer, f)
print("Step 1 Success: CSV and AI Model created!") 
