from flask import Flask,render_template,Response,request, send_from_directory,session, send_file, jsonify, request,flash,redirect,url_for
import sqlite3
import smtplib
from email.mime.text import MIMEText
from pytesseract import pytesseract
import cv2
import pyttsx3
import re
import nltk
from keras.models import load_model
from nltk.stem import WordNetLemmatizer
import speech_recognition as sr
from gtts import gTTS
import os
from googletrans import Translator
import random
import numpy as np
import pickle
import json
import speech_recognition as sr
from datetime import datetime

lemmatizer = WordNetLemmatizer()

app = Flask(__name__)
app.config['SECRET_KEY'] = '7103'



model = load_model("chatbot_model.h5")
intents = json.loads(open("intents.json").read())
words = pickle.load(open("words.pkl", "rb"))
classes = pickle.load(open("classes.pkl", "rb"))




database="Expenses.db"

def createtable():
    conn=sqlite3.connect(database)
    cursor=conn.cursor()
    cursor.execute("create table if not exists register(id integer primary key autoincrement, name text,email text,password text,status text)")
    cursor.execute('''CREATE TABLE IF NOT EXISTS expenses (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    email TEXT,
                    month TEXT,
                    income REAL,
                    emi REAL,
                    groceries REAL,
                    utilities REAL,
                    rent REAL,
                    transport REAL,
                    shopping REAL,
                    entertainment REAL,
                    savings REAL,
                    home_loan REAL DEFAULT 0,
                    gold_loan REAL DEFAULT 0,
                    personal_loan REAL DEFAULT 0,
                    home_paid REAL DEFAULT 0,
                    gold_paid REAL DEFAULT 0,
                    personal_paid REAL DEFAULT 0,
                    total_expense REAL
                )''')
    cursor.execute('''CREATE TABLE IF NOT EXISTS expenses_bill (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    email TEXT,
                    month TEXT,
                    income REAL,
                    emi REAL,
                    groceries REAL,
                    utilities REAL,
                    rent REAL,
                    transport REAL,
                    shopping REAL,
                    entertainment REAL,
                    savings REAL,
                    receipt TEXT,
                    total_expense REAL
                )''')
    conn.commit()
    conn.close()
createtable()





@app.route('/')
def home():
    return render_template('register.html')

@app.route('/expenses_details')
def expenses_details():
    return render_template('expenses_details.html')


@app.route('/dashboard')
def dashboard():
    return render_template('dashboard.html')


@app.route('/ocr')
def ocr():
    return render_template('ocr.html')

@app.route('/register', methods=["GET","POST"])
def register():
    if request.method=="POST":
        name=request.form['name']
        email=request.form['email']

        password=request.form['password']
        conn=sqlite3.connect(database)
        cursor=conn.cursor()
        cursor.execute(" SELECT email FROM register WHERE email=?",(email,))
        registered=cursor.fetchall()
        if registered:
            return render_template('register.html', alert_message="Email Already Registered")
        else:
            cursor.execute("insert into register(name,email,password,status) values(?,?,?,?)",(name,email,password,0))
            conn.commit()
            return render_template('login.html', alert_message="Registered Succussfully")
    return render_template('register.html')



@app.route('/login', methods=["GET", "POST"])
def login():
    global data
    global email
    if request.method == "POST":        
        email = request.form['email']
        password = request.form['password']
        conn = sqlite3.connect(database)
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM register WHERE email=? AND password=?", (email, password))
        data = cursor.fetchone()


        if data is None:
            return render_template('register.html', alert_message="Email Not Registered or Check Password")
        else:
            session['email'] = email
            return render_template('dashboard.html')

    return render_template('login.html')


def send_alert_email1(to_email, month, income, expense_data, total_expense, limit):
    expense_details = "\n".join([f"{field.capitalize()}: ₹{expense}" for field, expense in expense_data.items()])
    
    msg = MIMEText(f"""
    Alert: Your total monthly expenses ₹{total_expense} have exceeded the limit of ₹{limit}.

    Expense Details for the month of {month}:
    Income: ₹{income}
    {expense_details}
    
    Total Expenses: ₹{total_expense}
    """)
    msg['Subject'] = 'Monthly Expense Alert 🚨'
    msg['From'] = 'srivarshinicp2005@gmail.com'  
    msg['To'] = to_email

    try:
        with smtplib.SMTP_SSL('smtp.gmail.com', 465) as server:
            server.login('srivarshinicp2005@gmail.com', 'vqfewudtpmkhulax')  
            server.send_message(msg)
        print("Email sent successfully.")
    except Exception as e:
        print("Email send failed:", e)
        
        
@app.route('/expenses', methods=['GET', 'POST'])
def expenses():
    if request.method == 'POST':
        email = session.get('email', 'testuser@gmail.com')
        month = request.form['month']
        income = float(request.form['income'])

        fields = ['emi', 'groceries', 'utilities', 'rent', 'transport', 'shopping', 'entertainment', 'savings']
        expense_data = {f: float(request.form.get(f, 0)) for f in fields}

        loan_type = request.form.get('loan_type', '')
        loan_amount = float(request.form.get('loan_amount', 0))

        home_paid = gold_paid = personal_paid = 0
        if loan_type == 'home_loan':
            home_paid = loan_amount
        elif loan_type == 'gold_loan':
            gold_paid = loan_amount
        elif loan_type == 'personal_loan':
            personal_paid = loan_amount

        total_expense = sum(expense_data.values()) + home_paid + gold_paid + personal_paid
        limit = 0.8 * income

        if total_expense > limit:
            send_alert_email1(email, month, income, expense_data, total_expense, limit)

        HOME_LOAN = 100000.0
        GOLD_LOAN = 200000.0
        PERSONAL_LOAN = 150000.0

        conn = sqlite3.connect(database)
        c = conn.cursor()

        c.execute('''CREATE TABLE IF NOT EXISTS expenses (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        email TEXT, month TEXT, income REAL,
                        emi REAL, groceries REAL, utilities REAL, rent REAL,
                        transport REAL, shopping REAL, entertainment REAL, savings REAL,
                        home_loan REAL, gold_loan REAL, personal_loan REAL,
                        home_paid REAL, gold_paid REAL, personal_paid REAL,
                        total_expense REAL)''')

        c.execute('''CREATE TABLE IF NOT EXISTS loan_email_status (
                        email TEXT, loan_type TEXT, sent INTEGER DEFAULT 0)''')

        c.execute("SELECT * FROM expenses WHERE email=? AND month=?", (email, month))
        existing = c.fetchone()

        if existing:
            c.execute('''UPDATE expenses SET income=?, emi=?, groceries=?, utilities=?, rent=?,
                         transport=?, shopping=?, entertainment=?, savings=?, total_expense=?,
                         home_paid=home_paid+?, gold_paid=gold_paid+?, personal_paid=personal_paid+?
                         WHERE email=? AND month=?''',
                      (income, *expense_data.values(), total_expense,
                       home_paid, gold_paid, personal_paid, email, month))
        else:
            c.execute('''INSERT INTO expenses (email, month, income, emi, groceries, utilities, rent, transport,
                         shopping, entertainment, savings, home_loan, gold_loan, personal_loan,
                         home_paid, gold_paid, personal_paid, total_expense)
                         VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)''',
                      (email, month, income, *expense_data.values(), HOME_LOAN, GOLD_LOAN, PERSONAL_LOAN,
                       home_paid, gold_paid, personal_paid, total_expense))

        conn.commit()

        c.execute('''SELECT home_loan, gold_loan, personal_loan,
                            home_paid, gold_paid, personal_paid FROM expenses
                            WHERE email=? ORDER BY id DESC LIMIT 1''', (email,))
        loans = c.fetchone()

        if loans:
            loan_names = ['Home Loan', 'Gold Loan', 'Personal Loan']
            loan_keys = ['home_loan', 'gold_loan', 'personal_loan']
            total_loans = [loans[0], loans[1], loans[2]]
            paid_loans = [loans[3], loans[4], loans[5]]

            for i in range(3):
                if paid_loans[i] >= total_loans[i]:
                    c.execute("SELECT sent FROM loan_email_status WHERE email=? AND loan_type=?", (email, loan_keys[i]))
                    status = c.fetchone()

                    if not status or status[0] == 0:
                        send_loan_completion_email(email, loan_names[i], total_loans[i])
                        c.execute("INSERT OR REPLACE INTO loan_email_status (email, loan_type, sent) VALUES (?, ?, 1)",
                                  (email, loan_keys[i]))
                        conn.commit()
                        print(f"✅ {loan_names[i]} completed — email sent.")
                        break

        conn.commit()
        conn.close()

        return render_template('dashboard.html', alert_message='Expense & Loan data saved successfully!')

    return render_template('expense_details.html')

def send_loan_completion_email(to_email, loan_type, total_amount):
    """Send email when loan is fully paid."""
    msg = MIMEText(f"""
🎉 Congratulations! 🎉

You have successfully completed paying your {loan_type}.
Total Amount Paid: ₹{total_amount:.2f}

Great job staying on top of your finances!
""")
    msg['Subject'] = f'{loan_type} Payment Completed ✅'
    msg['From'] = 'srivarshinicp2005@gmail.com'
    msg['To'] = to_email

    try:
        with smtplib.SMTP_SSL('smtp.gmail.com', 465) as server:
            server.login('srivarshinicp2005@gmail.com', 'vqfewudtpmkhulax')  
            server.send_message(msg)
        print(f"✅ {loan_type} completion email sent successfully.")
    except Exception as e:
        print(f"❌ {loan_type} completion email failed:", e)

        
import os
from PIL import Image

UPLOAD_FOLDER = 'static/uploads'
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

path_to_tesseract = "C:\\Program Files (x86)\\Tesseract-OCR\\tesseract.exe"
pytesseract.tesseract_cmd = path_to_tesseract


def preprocess_image(image_path):
    image = cv2.imread(image_path)
    image = cv2.resize(image, (1000, 900))  
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)

    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    contrast_img = clahe.apply(gray)

    _, thresh = cv2.threshold(contrast_img, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)

    return thresh


def extract_total_amount(text):
    matches = re.findall(r'TOTAL[-:\s]*₹?(\d+)', text, re.IGNORECASE)
    if matches:
        return float(matches[-1])
    return 0.0


def extract_product_type(text):
    match = re.search(r'Product[:\s]+([A-Za-z]+)', text, re.IGNORECASE)
    if match:
        return match.group(1).strip().lower()  
    return ""




@app.route('/upload', methods=['POST'])
def upload():
    file = request.files['image']
    if file:
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], file.filename)
        file.save(filepath)

        preprocessed_img = preprocess_image(filepath)
        custom_config = r'--oem 3 --psm 4'
        extracted_text = pytesseract.image_to_string(preprocessed_img, config=custom_config)
        print(extracted_text)
        ocr_total = extract_total_amount(extracted_text)
        print(ocr_total)

        product_type = extract_product_type(extracted_text)
        print(product_type)
        
        email = session.get('email')
        conn = sqlite3.connect(database)
        c = conn.cursor()
        c.execute("SELECT month,income, emi, groceries, utilities, rent, transport, shopping, entertainment, savings FROM expenses WHERE email = ? ORDER BY id DESC LIMIT 1", (email,))
        row = c.fetchone()

        if row:
            month = row[0]
            income, emi, groceries, utilities, rent, transport, shopping, entertainment, savings = map(float, row[1:])

            if product_type == 'shopping':
                shopping += ocr_total
            elif product_type == 'groceries':
                groceries += ocr_total
            elif product_type == 'transport':
                transport += ocr_total
            elif product_type == 'utilities':
                utilities += ocr_total
            elif product_type == 'rent':
                rent += ocr_total
            elif product_type == 'entertainment':
                entertainment += ocr_total
            elif product_type == 'emi':
                emi += ocr_total
            elif product_type == 'savings':
                savings += ocr_total

            combined_total = emi + groceries + utilities + rent + transport + shopping + entertainment + savings

            threshold_margin = 5000
            if combined_total > (income - threshold_margin):
                send_alert_email(
                    email=email,
                    
                    subject="Expense Alert",
                    body=f"""📅 Monthly Expenses Summary

        Income: ₹{income}
        EMI: ₹{emi}
        Groceries: ₹{groceries}
        Utilities: ₹{utilities}
        Rent: ₹{rent}
        Transport: ₹{transport}
        Shopping: ₹{shopping}
        Entertainment: ₹{entertainment}
        Savings: ₹{savings}

        🧾 New Expense from Receipt: ₹{ocr_total} ({product_type.capitalize()})
        💸 Total Expenses This Month: ₹{combined_total}

        ⚠️ Alert: Your total expenses exceeded your income by ₹{combined_total - income}
        """
                )
                alert = f"⚠️ Alert sent! Your total expenses ₹{combined_total} exceed your income ₹{income}."
            else:
                alert = f"✅ No alert needed. Your total expenses ₹{combined_total} are within the income ₹{income}."

            c.execute('''INSERT INTO expenses_bill (
                            email, month, income, emi, groceries, utilities,
                            rent, transport, shopping, entertainment, savings,receipt,
                            total_expense
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?,?)''',
                      (email, month, income, emi, groceries, utilities,
                       rent, transport, shopping, entertainment, savings,str(ocr_total),
                       combined_total))
            conn.commit()
            import matplotlib.pyplot as plt


            labels = ['EMI', 'Groceries', 'Utilities', 'Rent', 'Transport', 'Shopping', 'Entertainment', 'Savings']
            values = [emi, groceries, utilities, rent, transport, shopping, entertainment, savings]

            filtered_labels = [label for i, label in enumerate(labels) if values[i] > 0]
            filtered_values = [value for value in values if value > 0]

            plt.figure(figsize=(6, 6))
            plt.pie(filtered_values, labels=filtered_labels, autopct='%1.1f%%', startangle=140)
            plt.title(f"Monthly income: ₹{income}", fontsize=14)
            plt.suptitle(f"Monthly Expense Distribution for {month}", fontsize=12)

            chart_path = os.path.join(app.config['UPLOAD_FOLDER'], 'expense_pie.png')
            plt.savefig(chart_path)
            plt.close()

        else:
            alert = "⚠️ No existing expense data found to compare."

        return render_template('ocr.html', text=extracted_text, uploaded_image=file.filename, ocr_total=ocr_total, alert=alert)

app.config['UPLOAD_FOLDER'] = os.path.join('static', 'uploads')

os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)


    
def send_alert_email(email, subject, body):
    from email.mime.text import MIMEText
    import smtplib
    print(email)
    msg = MIMEText(body)
    msg['Subject'] = subject
    msg['From'] = 'srivarshinicp2005@gmail.com'
    msg['To'] = email

    with smtplib.SMTP('smtp.gmail.com', 587) as smtp:
        smtp.starttls()
        smtp.login('srivarshinicp2005@gmail.com', 'vqfewudtpmkhulax')
        smtp.send_message(msg)


@app.route('/view_expenses')
def view_expenses():
    email = session.get('email')  
    conn = sqlite3.connect(database)
    c = conn.cursor()
    c.execute('''SELECT 
                    month, income, emi, groceries, utilities, rent, transport, 
                    shopping, entertainment, savings, total_expense,
                    home_loan, home_paid, 
                    gold_loan, gold_paid,
                    personal_loan, personal_paid
                 FROM expenses 
                 WHERE email = ?''', (email,))
    rows = c.fetchall()
    conn.close()
    return render_template('view_expenses.html', expenses=rows)


@app.route('/month_expenses')
def month_expenses():
    email = session.get('email')
    conn = sqlite3.connect(database)
    c = conn.cursor()

    c.execute('''
        SELECT 
            eb.month, 
            eb.income, eb.emi, eb.groceries, eb.utilities, eb.rent,
            eb.transport, eb.shopping, eb.entertainment, eb.savings,
            eb.receipt, eb.total_expense,
            e.home_loan, e.home_paid,
            e.gold_loan, e.gold_paid,
            e.personal_loan, e.personal_paid
        FROM expenses_bill eb
        LEFT JOIN expenses e 
            ON eb.email = e.email AND eb.month = e.month
        WHERE eb.email = ?
    ''', (email,))

    rows = c.fetchall()
    conn.close()
    return render_template('month_expenses.html', expenses=rows)



@app.route("/get", methods=["POST"])
def get_bot_response():
    msg = request.form["msg"]
    return chatbot_response(msg)


import re
import math

expense_context = {}

def chatbot_response(msg):
    messg = msg.lower()

    product_prices = {
        'car': 800000,
        'bike': 120000,
        'laptop': 60000,
        'tv': 40000,
        'fridge': 35000,
        'ac': 45000,
        'mobile': 30000
    }

    match = re.search(r'\b\d+(?:,\d{3})*(?:\.\d+)?\b', msg)
    if match and any(x in messg for x in ['salary', 'income', 'earn', 'monthly']):
        salary = float(match.group().replace(',', ''))
        monthly_saving = salary * 0.4  
        
        expense_context['salary'] = salary
        expense_context['monthly_saving'] = monthly_saving

        return f"Your monthly saving is ₹{monthly_saving:.0f}. Now tell me the product name."

    for product in product_prices.keys():
        if product in messg:
            expense_context['product'] = product

            if 'monthly_saving' not in expense_context:
                return "First tell me your monthly salary. 💰"

            price = product_prices[product]
            months_needed = math.ceil(price / expense_context['monthly_saving'])

            return (f"Product: {product.capitalize()}\n"
                    f"Price: ₹{price}\n"
                    f"Your monthly saving: ₹{expense_context['monthly_saving']:.0f}\n"
                    f"👉 You need {months_needed} months to buy this product.")

    ints = predict_class(msg, model)
    return getResponse(ints, intents)


def clean_up_sentence(sentence):
    sentence_words = nltk.word_tokenize(sentence)
    sentence_words = [lemmatizer.lemmatize(word.lower()) for word in sentence_words]
    return sentence_words


def bow(sentence, words, show_details=True):
    sentence_words = clean_up_sentence(sentence)

    bag = [0] * len(words)
    for s in sentence_words:
        for i, w in enumerate(words):
            if w == s:
                bag[i] = 1
                if show_details:
                    print(f"found in bag: {w}")
    return np.array(bag)


def predict_class(sentence, model):
    p = bow(sentence, words, show_details=False)
    res = model.predict(np.array([p]))[0]
    ERROR_THRESHOLD = 0.25
    results = [[i, r] for i, r in enumerate(res) if r > ERROR_THRESHOLD]

    results.sort(key=lambda x: x[1], reverse=True)
    return_list = []
    for r in results:
        return_list.append({"intent": classes[r[0]], "probability": str(r[1])})
    
    return return_list


def getResponse(ints, intents_json):
    if not ints:  
        return "Sorry, I didn't understand that. Could you please clarify?"

    tag = ints[0]["intent"]
    list_of_intents = intents_json["intents"]
    for i in list_of_intents:
        if i["tag"] == tag:
            result = random.choice(i["responses"])
            break
    return result

    

import webbrowser

    
if __name__ == "__main__":
    webbrowser.open("http://127.0.0.1:1000")  
    app.run(port=1000)
