import sqlite3
import os
from flask import Flask, render_template, request, redirect, session, url_for, flash, jsonify
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
import requests
import utilities as util
from datetime import datetime
from urllib.parse import quote
import calendar



app = Flask(__name__)
app.secret_key = 'secret_key'


# ---Create database tables---
def init_db():
    conn = sqlite3.connect('database.db')
    cursor = conn.cursor()

    # Create users table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL UNIQUE,
            password TEXT NOT NULL,
            currency TEXT DEFAULT '₹'
        )
    ''')

    # Existing income and expense tables
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS income (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            source TEXT NOT NULL,
            amount REAL NOT NULL
        )
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS expense (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            source TEXT NOT NULL,
            amount REAL NOT NULL
        )
    ''')

    conn.commit()
    conn.close()


# Pg-1. Register page
@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        password = generate_password_hash(request.form['password'])

        conn = sqlite3.connect('database.db')
        cursor = conn.cursor()
        try:
            cursor.execute("INSERT INTO users (username, password) VALUES (?, ?)", (username, password))
            conn.commit()
        except sqlite3.IntegrityError:
            flash("Username already exists. Please choose another.")
            return redirect('/register')
        conn.close()
        return redirect('/login')
    return render_template('register.html')


# Pg-2. Login page
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']

        conn = sqlite3.connect('database.db')
        cursor = conn.cursor()
        cursor.execute("SELECT id, password FROM users WHERE username = ?", (username,))
        user = cursor.fetchone()
        conn.close()

        if user and check_password_hash(user[1], password):
            session['user_id'] = user[0]
            session['username'] = username
            return redirect('/home')
        else:
            flash("Invalid credentials")
            return redirect('/login')

    return render_template('login.html')


# Pg-3. Profile
@app.route('/profile')
def profile():
    # Replace with actual user data later
    username = session.get('username', 'Guest')
    return render_template('profile.html', username=username)

# Pg-3.1. Logout
@app.route('/logout')
def logout():
    session.clear()
    return redirect('/login')


# Pg-4. Home/dashboard page
@app.route('/')
@app.route('/home')
def home():
    if 'user_id' not in session:
        return redirect('/login')

    user_id = session['user_id']
    date_range = request.args.get('date_range', '')
    
    # Parse date_range (expected: "YYYY-MM-DD to YYYY-MM-DD")
    
    if not date_range:
        # Default to current month
        today = datetime.today()
        start_date = today.replace(day=1).strftime("%Y-%m-%d")
        
        # Get last day of the month
        last_day = calendar.monthrange(today.year, today.month)[1]
        end_date = today.replace(day=last_day).strftime("%Y-%m-%d")

        default_range = f"{start_date} to {end_date}"
        return redirect(f"/home?date_range={quote(default_range)}")

    if ' to ' in date_range:
        start_date, end_date = date_range.split(' to ')
    else:
        start_date = date_range
        end_date = date_range
    
    #  -------- First ever date approach without 'this month' defauult --------
    # start_date = None
    # end_date = None
    # if ' to ' in date_range:
    #     start_date, end_date = date_range.split(' to ')
    # elif date_range:
    #     start_date = date_range  # fallback if only one date selected
    
    # Build date filter clause
    # date_clause = ""
    # params = [user_id]
    # -------- --------

    # Build date filter clause
    date_clause = "AND date BETWEEN ? AND ?"
    params = [user_id, start_date + " 00:00:00", end_date + " 23:59:59"]

    #  -------- First ever date approach without 'this month' defauult --------
    # if start_date and end_date:
    #     date_clause = "AND date BETWEEN ? AND ?"
    #     params += [start_date + " 00:00:00", end_date + " 23:59:59"]
    # elif start_date:
    #     date_clause = "AND date(date) = date(?)"
    #     params += [start_date]
    # -------- --------
    

    conn = sqlite3.connect('database.db')
    cursor = conn.cursor()

    # GET Total Income (with date filter if applied)
    cursor.execute(f"""
        SELECT SUM(amount) FROM income
        WHERE user_id = ? {date_clause}
    """, params)
    total_income = cursor.fetchone()[0] or 0

    # GET Total Expense (with same date filter)
    cursor.execute(f"""
        SELECT SUM(amount) FROM expense
        WHERE user_id = ? {date_clause}
    """, params)
    total_expense = cursor.fetchone()[0] or 0

    conn.close()

    net_balance = total_income - total_expense

    return render_template(
        'home_page.html',
        total_income=total_income,
        total_expense=total_expense,
        net_balance=net_balance,
        date_range=date_range  # Send back to frontend to persist Flatpickr state
    )



# Pg-5. Income page (GET = form, POST = save data)
@app.route('/income', methods=['GET', 'POST'])
def income():
    if 'user_id' not in session:
        return redirect('/login')
    
    user_id = session['user_id']
    edit_id = request.args.get('edit')
    date_range = request.args.get('date_range', '')
    
    # Parse date_range (expected: "YYYY-MM-DD to YYYY-MM-DD")
    
    if not date_range:
        today = datetime.today()
        start_date = today.replace(day=1).strftime("%Y-%m-%d")
        last_day = calendar.monthrange(today.year, today.month)[1]
        end_date = today.replace(day=last_day).strftime("%Y-%m-%d")
        date_range = f"{start_date} to {end_date}"


    if ' to ' in date_range:
        start_date, end_date = date_range.split(' to ')
    else:
        start_date = date_range
        end_date = date_range
        
    # Build date filter clause
    date_clause = "AND date BETWEEN ? AND ?"
    params = [user_id, start_date + " 00:00:00", end_date + " 23:59:59"]

                                        # date_range = request.args.get('date_range', '')

                                        # # Step 1: If no range is selected, use current month
                                        # if not date_range:
                                        #     today = datetime.today()
                                        #     start = today.replace(day=1).strftime("%Y-%m-%d")
                                        #     end = today.strftime("%Y-%m-%d")
                                        #     date_range = f"{start} to {end}"

                                        # # Step 2: Use your existing clause-building logic
                                        # clause = ""
                                        # date_params = []
                                        # if "to" in date_range:
                                        #     start, end = [d.strip() for d in date_range.split("to")]
                                        #     clause = "AND date BETWEEN ? AND ?"
                                        #     date_params = [start + " 00:00:00", end + " 23:59:59"]
                                        # elif date_range:
                                        #     clause = "AND date(date) = date(?)"
                                        #     date_params = [date_range.strip()]



    if request.method == 'POST':
        source = request.form['source']
        amount = request.form['amount']
        category = request.form.get('category') or 'Other'
        date = request.form.get('date')
        if date:
            date = date.replace("T", " ")  # Convert HTML input to match DB format
        else:
            date = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        
        conn = sqlite3.connect('database.db')
        cursor = conn.cursor()
        cursor.execute("INSERT INTO income (user_id, source, amount, category, date) VALUES (?, ?, ?, ?, ?)", 
                       (user_id, source, amount, category, date))
        conn.commit()
        conn.close()
        return redirect(f"/income?date_range={quote(date_range)}")

    # GET: fetch all income entries
    conn = sqlite3.connect('database.db')
    cursor = conn.cursor()

    # cursor.execute("SELECT id, source, amount, category, date FROM income WHERE user_id = ?", (user_id,))
    cursor.execute(f"""
    SELECT id, source, amount, category, date 
    FROM income 
    WHERE user_id = ? {date_clause}
""", params)

    incomes = cursor.fetchall()

    cursor.execute("SELECT name FROM categories WHERE type = 'income' OR type = 'both'")
    income_categories = [row[0] for row in cursor.fetchall()]

    conn.close()


    return render_template('income_page.html', incomes=incomes, income_categories=income_categories, date_range=date_range)

# Pg-5.2. Handle Editing / Removing Income entries
@app.route('/delete_income/<int:income_id>', methods=['POST'])
def delete_income(income_id):
    if 'user_id' not in session:
        return redirect('/login')

    conn = sqlite3.connect('database.db')
    cursor = conn.cursor()
    cursor.execute("DELETE FROM income WHERE id = ? AND user_id = ?", (income_id, session['user_id']))
    conn.commit()
    conn.close()

    flash("Income entry deleted.")
    return redirect('/income')

@app.route('/edit_income/<int:income_id>', methods=['POST'])
def edit_income(income_id):
    new_source = request.form['source']
    new_amount = request.form['amount']
    new_category = request.form.get('category')
    conn = sqlite3.connect('database.db')
    cursor = conn.cursor()
    cursor.execute("UPDATE income SET source = ?, amount = ?, category = ? WHERE id = ? AND user_id = ?", (new_source, new_amount, new_category, income_id, session['user_id']))
    conn.commit()
    conn.close()
    return redirect(url_for('income'))

# Pg-6. Expense page
@app.route('/expense', methods=['GET', 'POST'])
def expense():
    if 'user_id' not in session:
        return redirect('/login')

    user_id = session['user_id']
    edit_id = request.args.get('edit')
    date_range = request.args.get('date_range', '')
    
    # Parse date_range (expected: "YYYY-MM-DD to YYYY-MM-DD")
    
    if not date_range:
        today = datetime.today()
        start_date = today.replace(day=1).strftime("%Y-%m-%d")
        last_day = calendar.monthrange(today.year, today.month)[1]
        end_date = today.replace(day=last_day).strftime("%Y-%m-%d")
        date_range = f"{start_date} to {end_date}"


    if ' to ' in date_range:
        start_date, end_date = date_range.split(' to ')
    else:
        start_date = date_range
        end_date = date_range
        
    # Build date filter clause
    date_clause = "AND date BETWEEN ? AND ?"
    params = [user_id, start_date + " 00:00:00", end_date + " 23:59:59"]

    if request.method == 'POST':
        source = request.form['source']
        amount = request.form['amount']
        category = request.form['category']
        date = request.form.get('date')
        if date:
            date = date.replace("T", " ")  # Convert HTML input to match DB format
        else:
            date = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        
        conn = sqlite3.connect('database.db')
        cursor = conn.cursor()
        cursor.execute("INSERT INTO expense (user_id, source, amount, category, date) VALUES (?, ?, ?, ?, ?)",
                       (user_id, source, amount, category, date))
        conn.commit()
        conn.close()

        # Clear OCR session data
        session.pop('ocr_source', None)
        session.pop('ocr_amount', None)

        return redirect(f"/expense?date_range={quote(date_range)}")


    # GET: fetch all expense entries
    conn = sqlite3.connect('database.db')
    cursor = conn.cursor()
    # cursor.execute("SELECT id, source, amount, category, receipt_filename, date FROM expense WHERE user_id = ?", (user_id,))
    cursor.execute(f"""
    SELECT id, source, amount, category, receipt_filename, date 
    FROM expense 
    WHERE user_id = ? {date_clause}
""", params)


    expenses = cursor.fetchall()

    # Fetch available expense categories
    cursor.execute("SELECT name FROM categories WHERE type = 'expense' OR type = 'both'")
    expense_categories = [row[0] for row in cursor.fetchall()]

    conn.close()

    # Fetch OCR data from session (if any)
    ocr_source = session.get('ocr_source', '')
    ocr_amount = session.get('ocr_amount', '')
    focus_input = session.pop('focus_input', False)

    return render_template('expense_page.html', expenses=expenses, ocr_source=ocr_source,
                           ocr_amount=ocr_amount, focus_input=focus_input,
                           expense_categories=expense_categories, date_range=date_range)



# ---Create an uploads folder if it doesn't exist---
UPLOAD_FOLDER = 'static/uploads'
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER


# Pg-6.1. Handle Uploading and Processing of Image OCR
@app.route('/upload_receipt', methods=['POST'])
def upload_receipt():
    if 'user_id' not in session:
        return redirect('/login')

    if 'receipt' not in request.files:
        flash('No file part')
        return redirect('/expense')

    file = request.files['receipt']
    if file.filename == '':
        flash('No selected file')
        return redirect('/expense')

    # Save the uploaded file securely
    filename = secure_filename(file.filename)
    filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
    file.save(filepath)

    flash('Receipt uploaded successfully.')

    # 🧠 OCR logic using OCR.Space
    try:
        with open(filepath, 'rb') as f:
            response = requests.post(
                'https://api.ocr.space/parse/image',
                files={'filename': f},
                data={
                    'apikey': 'helloworld',  # You can replace with real key if needed
                    'language': 'eng',
                    'isOverlayRequired': False
                }
            )
        result = response.json()
        parsed_text = result['ParsedResults'][0]['ParsedText']

        if not parsed_text.strip():
            flash("No text found in receipt.")
            return redirect('/expense')
        
        source, amount = util.parse_receipt_text(parsed_text)

        if source and amount:
            flash(f"Extracted details have been filled...")
            # Optional: Pre-fill a form or auto-insert into DB
        else:
            flash("Couldn't auto-extract source or amount. Please enter manually.")


        # Store in session to pre-fill the form
        session['ocr_source'] = source
        session['ocr_amount'] = amount
        session['focus_input'] = True
        
        # Store the receipt filename in database
        conn = sqlite3.connect('database.db')
        cursor = conn.cursor()
        cursor.execute('INSERT INTO expense (user_id, source, amount, receipt_filename) VALUES (?, ?, ?, ?)', (session['user_id'], session['ocr_source'], session['ocr_amount'], filename))
        conn.commit()
        conn.close()

        
    except Exception as e:
        print("OCR error:", e)
        flash("Something went wrong during receipt scanning.")

    return redirect('/expense')

# Pg-6.2. Handle Editing / Removing Expense entries
@app.route('/delete_expense/<int:expense_id>', methods=['POST'])
def delete_expense(expense_id):
    if 'user_id' not in session:
        return redirect('/login')

    conn = sqlite3.connect('database.db')
    cursor = conn.cursor()

    # Fetch the receipt filename before deleting
    cursor.execute("SELECT receipt_filename FROM expense WHERE id = ? AND user_id = ?", (expense_id, session['user_id']))
    result = cursor.fetchone()

    if result:
        receipt_filename = result[0]
        # Delete from DB
        cursor.execute("DELETE FROM expense WHERE id = ? AND user_id = ?", (expense_id, session['user_id']))
        conn.commit()
        conn.close()

        # Delete associated file from static/uploads
        if receipt_filename:
            receipt_path = os.path.join(app.config['UPLOAD_FOLDER'], receipt_filename)
            if os.path.exists(receipt_path):
                os.remove(receipt_path)

        flash('Expense deleted successfully.')
    else:
        flash('Expense not found or unauthorized.')

    return redirect('/expense')


@app.route('/edit_expense/<int:expense_id>', methods=['GET', 'POST'])
def edit_expense(expense_id):
    new_source = request.form['source']
    new_amount = request.form['amount']
    new_category = request.form.get('category')
    conn = sqlite3.connect('database.db')
    cursor = conn.cursor()
    cursor.execute("UPDATE expense SET source = ?, amount = ?, category = ? WHERE id = ? AND user_id = ?", (new_source, new_amount, new_category, expense_id, session['user_id']))
    conn.commit()
    conn.close()
    return redirect(url_for('expense'))


# Pg-| Charts using categories
# Helper to apply date range filter dynamically
def build_date_filter_clause(date_range):
    clause = ""
    params = []
    if date_range:
        try:
            if "to" in date_range:
                start, end = [d.strip() for d in date_range.split("to")]
                clause = "AND date BETWEEN ? AND ?"
                params = [start + " 00:00:00", end + " 23:59:59"]
            else:
                clause = "AND date(date) = date(?)"
                params = [date_range.strip()]
        except:
            pass  # silently ignore malformed dates
    return clause, params

@app.route('/api/income-category-data')
def income_category_data():
    if 'user_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401

    user_id = session['user_id']
    date_range = request.args.get('date_range', '')
    clause, date_params = build_date_filter_clause(date_range)

    conn = sqlite3.connect('database.db')
    cursor = conn.cursor()
    cursor.execute(f"""
        SELECT category, SUM(amount) FROM income 
        WHERE user_id = ? {clause}
        GROUP BY category
    """, [user_id] + date_params)
    results = cursor.fetchall()
    conn.close()

    labels = [row[0] or "Other" for row in results]
    data = [row[1] for row in results]
    return jsonify({'labels': labels, 'data': data})

@app.route('/api/expense-category-data')
def expense_category_data():
    if 'user_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401

    user_id = session['user_id']
    date_range = request.args.get('date_range', '')
    clause, date_params = build_date_filter_clause(date_range)

    conn = sqlite3.connect('database.db')
    cursor = conn.cursor()
    cursor.execute(f"""
        SELECT category, SUM(amount) FROM expense 
        WHERE user_id = ? {clause}
        GROUP BY category
    """, [user_id] + date_params)
    results = cursor.fetchall()
    conn.close()

    labels = [row[0] or "Other" for row in results]
    data = [row[1] for row in results]
    return jsonify({'labels': labels, 'data': data})


if __name__ == '__main__':
    init_db()
    app.run(debug=True)
