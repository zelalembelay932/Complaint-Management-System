# complaint_management_system/app.py
from flask import Flask, request, render_template, redirect, url_for, session, flash
import mysql.connector # Keep for error handling type check
import datetime
import threading

# Import helper functions
from database import init_db, get_db_connection
from notifications import notify_user_async

# --- Application Setup ---
app = Flask(__name__)
# IMPORTANT: Use a strong, randomly generated secret key in production
# You can generate one using: python -c 'import os; print(os.urandom(24))'
app.secret_key = 'replace_this_with_a_real_secret_key'

# --- Database Initialization ---
# Initialize DB when the Flask app starts
# In a production environment, you might run this as a separate script
# or use a migration tool like Alembic.
init_db()

# --- Routes ---

# --- Public Routes ---
@app.route('/')
def home():
    """Renders the public home page."""
    return render_template("home.html")

@app.route('/complaint-form')
def complaint_form():
    """Renders the complaint submission form."""
    return render_template("complaint_form.html")

@app.route('/submit-complaint', methods=['POST'])
def submit_complaint():
    """Handles the submission of a new complaint."""
    # Retrieve all form data
    first_name = request.form.get('first_name')
    last_name = request.form.get('last_name')
    phone = request.form.get('phone')
    email = request.form.get('email')
    user_password = request.form.get('user_password') # WARNING: Store hashed password!
    date_of_incident = request.form.get('date_of_incident')
    time_of_incident = request.form.get('time_of_incident') or None # Handle empty time
    place_of_incident = request.form.get('place_of_incident')
    street_address = request.form.get('street_address')
    street_address2 = request.form.get('street_address2')
    region = request.form.get('region')
    postal_code = request.form.get('postal_code')
    country = request.form.get('country')
    department = request.form.get('department')
    description = request.form.get('description')
    impact = request.form.get('impact')

    # Basic validation (more robust validation is recommended)
    if not all([first_name, last_name, phone, email, user_password, date_of_incident, country, department, description]):
        flash("Please fill in all required fields.", "warning")
        # Re-render form with entered data (optional, requires passing data back)
        return redirect(url_for('complaint_form'))

    conn = get_db_connection()
    if not conn:
        flash("Database connection error. Please try again later.", "danger")
        return redirect(url_for('complaint_form'))

    cursor = conn.cursor()
    try:
        # Check if email already exists (simple check)
        # A separate users table would make this cleaner
        cursor.execute("SELECT id FROM complaints WHERE email = %s LIMIT 1", (email,))
        existing_user = cursor.fetchone()
        if existing_user:
             flash("An account with this email already exists. Please login.", "warning")
             return redirect(url_for('user_login'))

        # ---!!! IMPORTANT: Hash the password before storing !!!---
        # from werkzeug.security import generate_password_hash
        # hashed_password = generate_password_hash(user_password)
        hashed_password = user_password # Replace with actual hashing

        insert_query = """
          INSERT INTO complaints
          (first_name, last_name, phone, email, user_password, date_of_incident, time_of_incident,
           place_of_incident, street_address, street_address2, region, postal_code, country,
           department, description, impact, status, submitted_at)
          VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """
        current_time = datetime.datetime.now()
        cursor.execute(insert_query, (
            first_name, last_name, phone, email, hashed_password, date_of_incident, time_of_incident,
            place_of_incident, street_address, street_address2, region, postal_code, country,
            department, description, impact, 'Pending', current_time
        ))
        conn.commit()
        flash("Complaint submitted successfully! You can now login.", "success")

        # Log the user in immediately after successful submission/registration
        session['user_logged_in'] = True
        session['user_email'] = email
        session['user_first_name'] = first_name # Store name for greeting
        return redirect(url_for('user_dashboard'))

    except mysql.connector.Error as err:
        conn.rollback() # Rollback changes on error
        print(f"Database Error on complaint submission: {err}")
        flash(f"Failed to submit complaint due to a database error.", "danger")
        return redirect(url_for('complaint_form'))
    except Exception as e:
        conn.rollback()
        print(f"Unexpected Error on complaint submission: {e}")
        flash("An unexpected error occurred. Please try again.", "danger")
        return redirect(url_for('complaint_form'))
    finally:
        if conn and conn.is_connected():
            cursor.close()
            conn.close()

# --- User Routes ---
@app.route('/user/login', methods=['GET', 'POST'])
def user_login():
    """Handles user login."""
    if request.method == 'POST':
        email = request.form.get('email')
        user_password = request.form.get('user_password')
        conn = get_db_connection()
        if not conn:
            return render_template("user_login.html", error="Database connection error.")

        cursor = conn.cursor(dictionary=True, buffered=True)
        try:
            # Fetch user based on email. Assumes first record holds credentials.
            # ---!!! A separate 'users' table is STRONGLY recommended !!!---
            cursor.execute("SELECT email, user_password, first_name FROM complaints WHERE email = %s ORDER BY submitted_at ASC LIMIT 1", (email,))
            user_record = cursor.fetchone()

            if user_record:
                # ---!!! IMPORTANT: Verify hashed password !!!---
                # from werkzeug.security import check_password_hash
                # if check_password_hash(user_record['user_password'], user_password):
                if user_record['user_password'] == user_password: # Replace with hash check
                    session['user_logged_in'] = True
                    session['user_email'] = email
                    session['user_first_name'] = user_record['first_name']
                    flash(f"Welcome back, {user_record['first_name']}!", "success")
                    # Redirect to intended page or dashboard
                    next_page = request.args.get('next')
                    return redirect(next_page or url_for('user_dashboard'))
                else:
                    error = "Invalid email or password."
                    return render_template("user_login.html", error=error)
            else:
                error = "No account found with that email."
                return render_template("user_login.html", error=error)
        except mysql.connector.Error as err:
             print(f"Database Error during user login: {err}")
             return render_template("user_login.html", error="Database error during login.")
        finally:
            if conn and conn.is_connected():
                cursor.close()
                conn.close()

    # If GET request or login failed
    return render_template("user_login.html")

@app.route('/user/logout')
def user_logout():
    """Logs the user out."""
    session.pop('user_logged_in', None)
    session.pop('user_email', None)
    session.pop('user_first_name', None)
    flash("You have been logged out.", "info")
    return redirect(url_for('home'))

# Decorator to protect user routes
from functools import wraps

def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not session.get('user_logged_in'):
            flash("Please login to access this page.", "warning")
            return redirect(url_for('user_login', next=request.url))
        return f(*args, **kwargs)
    return decorated_function

@app.route('/user/dashboard')
@login_required
def user_dashboard():
    """Displays the user's dashboard with stats and recent complaints."""
    email = session.get('user_email')
    conn = get_db_connection()
    if not conn:
        flash("Database connection error.", "danger")
        return render_template("user_dashboard.html", complaints=[], stats={}, user_info={})

    cursor = conn.cursor(dictionary=True, buffered=True)
    complaints = []
    stats = {'total': 0, 'pending_or_progress': 0, 'resolved': 0}
    user_info = {'email': email, 'first_name': session.get('user_first_name', '')}

    try:
        cursor.execute("SELECT * FROM complaints WHERE email = %s ORDER BY submitted_at DESC LIMIT 10", (email,))
        complaints = cursor.fetchall()
        cursor.execute("SELECT COUNT(*) AS count FROM complaints WHERE email = %s", (email,))
        stats['total'] = cursor.fetchone()['count']
        cursor.execute("SELECT COUNT(*) AS count FROM complaints WHERE email = %s AND status != 'Resolved'", (email,))
        stats['pending_or_progress'] = cursor.fetchone()['count']
        cursor.execute("SELECT COUNT(*) AS count FROM complaints WHERE email = %s AND status = 'Resolved'", (email,))
        stats['resolved'] = cursor.fetchone()['count']
    except mysql.connector.Error as err:
        print(f"Database Error fetching user dashboard data: {err}")
        flash("Error fetching dashboard data.", "danger")
    finally:
        if conn and conn.is_connected():
            cursor.close()
            conn.close()

    return render_template("user_dashboard.html", complaints=complaints, stats=stats, user_info=user_info)

@app.route('/user/profile')
@login_required
def user_profile():
    """Displays the user's profile information."""
    email = session.get('user_email')
    conn = get_db_connection()
    user_info = None
    if not conn:
         flash("Database connection error.", "danger")
         return render_template("user_profile.html", user_info={'email': email})

    cursor = conn.cursor(dictionary=True, buffered=True)
    try:
         # Fetch the first record associated with the email
         cursor.execute("SELECT first_name, last_name, email, phone, submitted_at FROM complaints WHERE email = %s ORDER BY submitted_at ASC LIMIT 1", (email,))
         user_info = cursor.fetchone()
    except mysql.connector.Error as err:
        print(f"Database Error fetching user profile: {err}")
        flash("Error fetching profile data.", "danger")
    finally:
        if conn and conn.is_connected():
            cursor.close()
            conn.close()

    return render_template("user_profile.html", user_info=user_info or {'email': email})

@app.route('/user/complaints')
@login_required
def user_complaints():
    """Displays all complaints submitted by the logged-in user."""
    email = session.get('user_email')
    conn = get_db_connection()
    complaints = []
    if not conn:
        flash("Database connection error.", "danger")
        return render_template("user_complaints.html", complaints=[])

    cursor = conn.cursor(dictionary=True, buffered=True)
    try:
        cursor.execute("SELECT * FROM complaints WHERE email = %s ORDER BY submitted_at DESC", (email,))
        complaints = cursor.fetchall()
    except mysql.connector.Error as err:
        print(f"Database Error fetching user complaints: {err}")
        flash("Error fetching complaints.", "danger")
    finally:
         if conn and conn.is_connected():
            cursor.close()
            conn.close()

    return render_template("user_complaints.html", complaints=complaints)

@app.route('/user/solved-complaints')
@login_required
def user_solved_complaints():
    """Displays solved complaints for the logged-in user."""
    email = session.get('user_email')
    conn = get_db_connection()
    complaints = []
    if not conn:
        flash("Database connection error.", "danger")
        return render_template("user_solved_complaints.html", complaints=[])

    cursor = conn.cursor(dictionary=True, buffered=True)
    try:
        cursor.execute("SELECT * FROM complaints WHERE email = %s AND status = 'Resolved' ORDER BY submitted_at DESC", (email,))
        complaints = cursor.fetchall()
    except mysql.connector.Error as err:
        print(f"Database Error fetching solved complaints: {err}")
        flash("Error fetching solved complaints.", "danger")
    finally:
        if conn and conn.is_connected():
            cursor.close()
            conn.close()

    return render_template("user_solved_complaints.html", complaints=complaints)

@app.route('/user/reset-password', methods=['GET', 'POST'])
@login_required
def user_reset_password():
    """Allows the logged-in user to reset their password."""
    email = session.get('user_email')
    if request.method == 'POST':
        new_password = request.form.get('new_password')
        if not new_password or len(new_password) < 6:
             flash("Password must be at least 6 characters long.", "danger")
             return render_template("user_reset_password.html", email=email)

        conn = get_db_connection()
        if not conn:
            flash("Database connection error.", "danger")
            return render_template("user_reset_password.html", email=email)

        cursor = conn.cursor()
        try:
            # ---!!! IMPORTANT: Hash the new password !!!---
            # hashed_password = generate_password_hash(new_password)
            hashed_password = new_password # Replace with actual hashing

            # ---!!! This updates ALL records with this email. Separate users table needed! ---!!!
            cursor.execute("UPDATE complaints SET user_password = %s WHERE email = %s", (hashed_password, email))
            conn.commit()
            flash("Password updated successfully!", "success")
            return redirect(url_for('user_profile'))
        except mysql.connector.Error as err:
            conn.rollback()
            print(f"Database Error updating user password: {err}")
            flash("Failed to update password due to a database error.", "danger")
        finally:
            if conn and conn.is_connected():
                cursor.close()
                conn.close()

    # For GET request
    return render_template("user_reset_password.html", email=email)


# --- Admin Routes ---
@app.route('/admin')
def admin_login_page():
    """Renders the admin login page."""
    if session.get('admin_logged_in'):
        return redirect(url_for('admin_dashboard'))
    return render_template("admin_login.html")

@app.route('/admin/login', methods=['POST'])
def admin_login():
    """Handles admin login attempts."""
    username = request.form.get('username')
    password = request.form.get('password')
    conn = get_db_connection()
    if not conn:
        return render_template("admin_login.html", error="Database connection error.")

    cursor = conn.cursor(dictionary=True, buffered=True)
    try:
        cursor.execute("SELECT * FROM admin_users WHERE username = %s", (username,))
        admin_record = cursor.fetchone()

        if admin_record:
             # ---!!! IMPORTANT: Verify hashed password !!!---
             # from werkzeug.security import check_password_hash
             # if check_password_hash(admin_record['password'], password):
             if admin_record['password'] == password: # Replace with hash check
                session['admin_logged_in'] = True
                session['admin_username'] = username
                flash("Admin login successful.", "success")
                return redirect(url_for('admin_dashboard'))
             else:
                error = "Invalid username or password."
                return render_template("admin_login.html", error=error)
        else:
            error = "Invalid username or password."
            return render_template("admin_login.html", error=error)

    except mysql.connector.Error as err:
        print(f"Database Error during admin login: {err}")
        return render_template("admin_login.html", error="Database error during login.")
    finally:
        if conn and conn.is_connected():
            cursor.close()
            conn.close()

@app.route('/admin/logout')
def admin_logout():
    """Logs the admin out."""
    session.pop('admin_logged_in', None)
    session.pop('admin_username', None)
    flash("Admin logged out.", "info")
    return redirect(url_for('admin_login_page'))

# Decorator to protect admin routes
def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not session.get('admin_logged_in'):
            flash("Admin privileges required to access this page.", "warning")
            return redirect(url_for('admin_login_page'))
        return f(*args, **kwargs)
    return decorated_function

@app.route('/admin/dashboard')
@admin_required
def admin_dashboard():
    """Displays the main admin dashboard with stats, chart, and actionable complaints."""
    conn = get_db_connection()
    if not conn:
        flash("Database connection error.", "danger")
        return render_template("admin_dashboard.html", stats={}, chart_data={}, complaints=[])

    cursor = conn.cursor(dictionary=True, buffered=True)
    stats = {"total": 0, "unsolved": 0, "solved": 0}
    chart_data = {"departments": [], "pending": [], "in_progress": [], "resolved": []}
    actionable_complaints = []

    try:
        # Stats
        cursor.execute("SELECT COUNT(*) AS total FROM complaints")
        stats['total'] = cursor.fetchone()['total']
        cursor.execute("SELECT COUNT(*) AS unsolved FROM complaints WHERE status != 'Resolved'")
        stats['unsolved'] = cursor.fetchone()['unsolved']
        cursor.execute("SELECT COUNT(*) AS solved FROM complaints WHERE status = 'Resolved'")
        stats['solved'] = cursor.fetchone()['solved']

        # Chart data
        cursor.execute("SELECT department, status, COUNT(*) AS count FROM complaints GROUP BY department, status")
        rows = cursor.fetchall()
        dept_status_counts = {}
        all_departments = set()
        for row in rows:
            dept = row["department"] or "Unknown"
            st = row["status"] or "Pending"
            cnt = row["count"]
            all_departments.add(dept)
            if dept not in dept_status_counts:
                dept_status_counts[dept] = {"Pending": 0, "In Progress": 0, "Resolved": 0}
            dept_status_counts[dept][st] = cnt

        departments = sorted(list(all_departments))
        chart_data = {
            "departments": departments,
            "pending": [dept_status_counts.get(d, {}).get("Pending", 0) for d in departments],
            "in_progress": [dept_status_counts.get(d, {}).get("In Progress", 0) for d in departments],
            "resolved": [dept_status_counts.get(d, {}).get("Resolved", 0) for d in departments]
        }

        # Actionable complaints for table
        cursor.execute("SELECT * FROM complaints WHERE status != 'Resolved' ORDER BY submitted_at DESC")
        actionable_complaints = cursor.fetchall()

    except mysql.connector.Error as err:
        print(f"Database Error fetching admin dashboard data: {err}")
        flash("Error fetching dashboard data.", "danger")
    finally:
        if conn and conn.is_connected():
            cursor.close()
            conn.close()

    return render_template("admin_dashboard.html", stats=stats, chart_data=chart_data, complaints=actionable_complaints)

@app.route('/admin/search', methods=['GET'])
@admin_required
def admin_search():
    """Handles admin search requests and displays results."""
    query = request.args.get('q', '').strip()
    complaints = []
    if query:
        search_pattern = f"%{query}%"
        conn = get_db_connection()
        if not conn:
            flash("Database connection error.", "danger")
            return render_template("admin_search_results.html", complaints=[], query=query)

        cursor = conn.cursor(dictionary=True, buffered=True)
        try:
            sql = """SELECT * FROM complaints
                     WHERE description LIKE %s OR department LIKE %s OR first_name LIKE %s
                     OR last_name LIKE %s OR email LIKE %s OR status LIKE %s OR id LIKE %s
                     ORDER BY submitted_at DESC"""
            # Use query directly if searching for ID, otherwise use pattern
            id_search_param = query if query.isdigit() else search_pattern
            cursor.execute(sql, (search_pattern, search_pattern, search_pattern, search_pattern,
                                 search_pattern, search_pattern, id_search_param))
            complaints = cursor.fetchall()
        except mysql.connector.Error as err:
             print(f"Database Error during admin search: {err}")
             flash("Error performing search.", "danger")
        finally:
            if conn and conn.is_connected():
                cursor.close()
                conn.close()
    else:
        flash("Please enter a search term.", "info")
        return redirect(url_for('admin_dashboard'))

    return render_template("admin_search_results.html", complaints=complaints)

@app.route('/admin/all-complaints')
@admin_required
def all_complaints():
    """Displays a list of all complaints."""
    conn = get_db_connection()
    complaints = []
    if not conn:
        flash("Database connection error.", "danger")
        return render_template("all_complaints.html", complaints=[])

    cursor = conn.cursor(dictionary=True, buffered=True)
    try:
        cursor.execute("SELECT * FROM complaints ORDER BY submitted_at DESC")
        complaints = cursor.fetchall()
    except mysql.connector.Error as err:
        print(f"Database Error fetching all complaints: {err}")
        flash("Error fetching complaints.", "danger")
    finally:
        if conn and conn.is_connected():
            cursor.close()
            conn.close()

    return render_template("all_complaints.html", complaints=complaints)

@app.route('/admin/solved-complaints')
@admin_required
def solved_complaints():
    """Displays a list of all solved complaints."""
    conn = get_db_connection()
    complaints = []
    if not conn:
        flash("Database connection error.", "danger")
        return render_template("solved_complaints.html", complaints=[])

    cursor = conn.cursor(dictionary=True, buffered=True)
    try:
        cursor.execute("SELECT * FROM complaints WHERE status = 'Resolved' ORDER BY submitted_at DESC")
        complaints = cursor.fetchall()
    except mysql.connector.Error as err:
        print(f"Database Error fetching solved complaints: {err}")
        flash("Error fetching solved complaints.", "danger")
    finally:
        if conn and conn.is_connected():
            cursor.close()
            conn.close()

    return render_template("solved_complaints.html", complaints=complaints)

@app.route('/admin/respond', methods=['POST'])
@admin_required
def admin_respond():
    """Handles admin response submission for a specific complaint."""
    complaint_id = request.form.get('complaint_id')
    admin_response = request.form.get('admin_response', '').strip()
    status = request.form.get('status')
    # Determine where to redirect based on hidden input from the form
    redirect_target = request.form.get('redirect_to', 'all_complaints') # Default to all_complaints

    if not complaint_id or not admin_response or not status:
        flash("Missing required fields (Complaint ID, Response, Status).", "danger")
        return redirect(url_for(redirect_target)) # Redirect back to originating page

    conn = get_db_connection()
    if not conn:
        flash("Database connection error.", "danger")
        return redirect(url_for(redirect_target))

    cursor = conn.cursor(dictionary=True, buffered=True)
    try:
        # Update the complaint
        update_query = "UPDATE complaints SET admin_response = %s, status = %s WHERE id = %s"
        cursor.execute(update_query, (admin_response, status, complaint_id))

        # Fetch user details for notification *before* committing
        cursor.execute("SELECT email, phone, first_name FROM complaints WHERE id = %s", (complaint_id,))
        result = cursor.fetchone()

        conn.commit()
        flash(f"Response submitted successfully for complaint ID {complaint_id}.", "success")

        # Send notifications if user details were found
        if result:
            notify_user_async(
                recipient_email=result.get('email'),
                recipient_phone=result.get('phone'),
                first_name=result.get('first_name', 'User'),
                complaint_id=complaint_id,
                admin_response=admin_response,
                status=status
            )
        else:
             print(f"Could not find user details for complaint ID {complaint_id} to send notifications.")

    except mysql.connector.Error as err:
        conn.rollback()
        print(f"Database Error responding to complaint {complaint_id}: {err}")
        flash(f"Failed to submit response due to a database error: {err}", "danger")
    except Exception as e:
        conn.rollback()
        print(f"Unexpected Error responding to complaint {complaint_id}: {e}")
        flash("An unexpected error occurred while submitting the response.", "danger")
    finally:
        if conn and conn.is_connected():
            cursor.close()
            conn.close()

    # Redirect back to the specified page
    return redirect(url_for(redirect_target))


@app.route('/admin/password-reset')
@admin_required
def admin_password_reset():
    """Renders the admin password reset page."""
    return render_template("password_reset.html")

@app.route('/admin/password-update', methods=['POST'])
@admin_required
def admin_password_update():
    """Handles the update of the admin password."""
    new_password = request.form.get('new_password')
    # Add stronger validation if needed
    if not new_password or len(new_password) < 8:
        flash("Password must be at least 8 characters long.", "danger")
        return render_template("password_reset.html")

    conn = get_db_connection()
    if not conn:
        flash("Database connection error.", "danger")
        return render_template("password_reset.html")

    cursor = conn.cursor()
    try:
        # ---!!! IMPORTANT: Hash the new password !!!---
        # hashed_password = generate_password_hash(new_password)
        hashed_password = new_password # Replace with actual hashing

        # Update password for the default 'admin' user.
        # In a multi-admin system, you'd likely target the logged-in admin's ID.
        update_query = "UPDATE admin_users SET password = %s WHERE username = 'admin'"
        cursor.execute(update_query, (hashed_password,))
        conn.commit()
        flash("Admin password updated successfully!", "success")
        return redirect(url_for('admin_dashboard'))
    except mysql.connector.Error as err:
        conn.rollback()
        print(f"Database Error updating admin password: {err}")
        flash("Failed to update admin password due to a database error.", "danger")
        return render_template("password_reset.html")
    finally:
        if conn and conn.is_connected():
            cursor.close()
            conn.close()


# --- Application Runner ---
if __name__ == '__main__':
    print("Starting Flask development server...")
    # debug=True enables auto-reloading and detailed error pages (disable in production)
    # host='0.0.0.0' makes the server accessible on your network (use '127.0.0.1' for local only)
    app.run(debug=True, host='0.0.0.0', port=5000)
