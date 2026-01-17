from flask import Flask, render_template, request, redirect, session, flash, make_response
import pymysql

app = Flask(__name__)
app.secret_key = "library_secret_key"

# ---------------- DATABASE CONNECTION ----------------
def get_db():
    return pymysql.connect(
        host="localhost",
        user="root",
        password="root", 
        database="librarydb", 
        cursorclass=pymysql.cursors.DictCursor
    )

# --- CACHE CONTROL (To prevent back button after logout) ---
@app.after_request
def add_header(response):
    response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
    response.headers["Pragma"] = "no-cache"
    response.headers["Expires"] = "0"
    return response

# ---------------- LOGIN ----------------
@app.route("/", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email")
        password = request.form.get("password")
        con = get_db()
        cur = con.cursor()
        cur.execute("SELECT * FROM users WHERE email=%s AND password=%s", (email, password))
        user = cur.fetchone()
        con.close()
        if user:
            session.clear()
            session["user_id"] = user["id"]
            session["user_name"] = user["name"]
            return redirect("/dashboard")
        else:
            flash("Invalid Email or Password")
    return render_template("login.html")

# ---------------- REGISTER ----------------
@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        data = (
            request.form.get("name"), request.form.get("email"), request.form.get("password"),
            request.form.get("class"), request.form.get("branch"), request.form.get("mobile_no"),
            request.form.get("gender"), request.form.get("address")
        )
        con = get_db()
        cur = con.cursor()
        try:
            # Registration data saving with class and branch
            query = """INSERT INTO users (name, email, password, `class`, branch, mobile_no, gender, address) 
                       VALUES (%s, %s, %s, %s, %s, %s, %s, %s)"""
            cur.execute(query, data)
            con.commit()
            flash("Registration Successful. Please Login.")
            return redirect("/")
        except Exception as e:
            con.rollback()
            flash(f"Error: {str(e)}")
        finally:
            con.close()
    return render_template("register.html")

# ---------------- DASHBOARD ----------------
@app.route("/dashboard")
def dashboard():
    if "user_id" not in session: return redirect("/")
    return render_template("dashboard.html", user=session["user_name"])

# ---------------- BROWSE BOOKS ----------------
@app.route("/books", methods=["GET", "POST"])
def books():
    if "user_id" not in session: return redirect("/")
    
    search = request.form.get("search")
    con = get_db()
    cur = con.cursor()
    
    if search:
        cur.execute("SELECT * FROM books WHERE title LIKE %s OR author LIKE %s", (f"%{search}%", f"%{search}%"))
    else:
        cur.execute("SELECT * FROM books")
        
    all_books = cur.fetchall()
    con.close()
    # current_user_id passed to allow only specific user to see 'Return' button
    return render_template("books.html", books=all_books, current_user_id=session["user_id"])

# ---------------- ISSUE BOOK ----------------
@app.route("/issue/<int:book_id>")
def issue_book(book_id):
    if "user_id" not in session: return redirect("/")
    
    con = get_db()
    cur = con.cursor()
    cur.execute("SELECT status FROM books WHERE id=%s", (book_id,))
    book = cur.fetchone()
    
    if book and book['status'] == 'Available':
        # Update book status and link it to current user
        cur.execute("UPDATE books SET status='Issued', issued_to=%s WHERE id=%s", (session["user_id"], book_id))
        cur.execute("INSERT INTO issue_history (user_id, book_id) VALUES (%s, %s)", (session["user_id"], book_id))
        con.commit()
        flash("Book Issued Successfully!")
    else:
        flash("Book is already issued by someone else.")
    con.close()
    return redirect("/books")

# ---------------- RETURN BOOK (SECURED) ----------------
@app.route("/return/<int:book_id>")
def return_book(book_id):
    if "user_id" not in session: return redirect("/")
    
    con = get_db()
    cur = con.cursor()
    # Security: Ensure only the issuer can return
    cur.execute("SELECT issued_to FROM books WHERE id=%s", (book_id,))
    book = cur.fetchone()
    
    if book and book['issued_to'] == session['user_id']:
        cur.execute("UPDATE books SET status='Available', issued_to=NULL WHERE id=%s", (book_id,))
        cur.execute("UPDATE issue_history SET return_date=NOW() WHERE book_id=%s AND user_id=%s AND return_date IS NULL", 
                    (book_id, session['user_id']))
        con.commit()
        flash("Book Returned Successfully!")
    else:
        flash("Unauthorized: Aap ye book return nahi kar sakte.")
        
    con.close()
    return redirect("/books")

# ---------------- PROFILE (UPDATED TO SHOW REGISTERED DATA) ----------------
@app.route("/profile")
def profile():
    if "user_id" not in session: return redirect("/")
    con = get_db()
    cur = con.cursor()
    # Fetching all registered fields like Class, Branch, Mobile
    cur.execute("SELECT * FROM users WHERE id=%s", (session["user_id"],))
    user_data = cur.fetchone()
    con.close()
    # Sending full user object to profile.html
    return render_template("profile.html", user=user_data)

# ---------------- HISTORY ----------------
@app.route("/history")
def history():
    if "user_id" not in session: return redirect("/")
    con = get_db()
    cur = con.cursor()
    cur.execute("""
        SELECT b.title, b.author, h.issue_date, h.return_date 
        FROM issue_history h 
        JOIN books b ON h.book_id = b.id 
        WHERE h.user_id = %s ORDER BY h.issue_date DESC
    """, (session["user_id"],))
    user_history = cur.fetchall()
    con.close()
    return render_template("history.html", history=user_history)

# ---------------- LOGOUT ----------------
@app.route("/logout")
def logout():
    session.clear()
    response = make_response(redirect("/"))
    response.set_cookie('session', '', expires=0)
    flash("Logged out successfully.")
    return response

if __name__ == "__main__":
    app.run(debug=True)