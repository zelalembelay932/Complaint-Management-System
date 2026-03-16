# complaint_management_system/database.py
import mysql.connector
import datetime # Needed for default admin user creation timestamp logic (though handled by DB now)

# Database Configuration (Consider moving to config file or environment variables)
DB_HOST = 'localhost'
DB_USER = 'root'
DB_PASSWORD = ''
DB_NAME = 'complaint_db'

def get_db_connection():
    """Establishes and returns a database connection."""
    try:
        conn = mysql.connector.connect(
            host=DB_HOST,
            user=DB_USER,
            password=DB_PASSWORD,
            database=DB_NAME
        )
        # print("Database connection successful.") # Optional: for debugging
        return conn
    except mysql.connector.Error as err:
        print(f"Database Connection Error: {err}")
        # In a real app, you might want to handle this more gracefully
        return None

def init_db():
    """Initializes the database schema and default admin user if necessary."""
    print("Initializing database...")
    try:
        # Connect without specifying database to create it if not exists
        conn = mysql.connector.connect(
            host=DB_HOST,
            user=DB_USER,
            password=DB_PASSWORD
        )
        cursor = conn.cursor()
        cursor.execute(f"CREATE DATABASE IF NOT EXISTS {DB_NAME} CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci")
        cursor.execute(f"USE {DB_NAME}")
        print(f"Database '{DB_NAME}' selected/created.")

        # Create complaints table
        # Using TEXT for description/impact/response for more flexibility than VARCHAR
        # Added INDEX on email for faster user lookups
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS complaints (
                id INT AUTO_INCREMENT PRIMARY KEY,
                first_name VARCHAR(100) NOT NULL,
                last_name VARCHAR(100) NOT NULL,
                phone VARCHAR(20) NOT NULL,
                email VARCHAR(100) NOT NULL,
                user_password VARCHAR(255) NOT NULL, -- Store hashed passwords in production!
                date_of_incident DATE,
                time_of_incident TIME,
                place_of_incident VARCHAR(255),
                street_address VARCHAR(255),
                street_address2 VARCHAR(255),
                region VARCHAR(100),
                postal_code VARCHAR(20),
                country VARCHAR(100),
                department VARCHAR(100) NOT NULL,
                description TEXT NOT NULL,
                impact TEXT,
                status VARCHAR(50) DEFAULT 'Pending',
                admin_response TEXT,
                submitted_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                INDEX idx_email (email) -- Index for faster login/lookup
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
        """)
        print("Table 'complaints' checked/created.")

        # Create admin_users table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS admin_users (
                id INT AUTO_INCREMENT PRIMARY KEY,
                username VARCHAR(50) UNIQUE NOT NULL,
                password VARCHAR(255) NOT NULL -- Store hashed passwords in production!
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
        """)
        print("Table 'admin_users' checked/created.")

        # Add default admin user if table is empty
        cursor.execute("SELECT COUNT(*) FROM admin_users")
        if cursor.fetchone()[0] == 0:
            # IMPORTANT: Use a strong, hashed password in a real application!
            # Example: from werkzeug.security import generate_password_hash
            # hashed_pass = generate_password_hash('YourSecurePassword')
            default_admin_user = 'admin'
            default_admin_pass = 'password' # CHANGE THIS IMMEDIATELY
            print(f"Attempting to insert default admin: {default_admin_user}")
            try:
                cursor.execute("INSERT INTO admin_users (username, password) VALUES (%s, %s)",
                               (default_admin_user, default_admin_pass))
                conn.commit()
                print(f"Default admin user '{default_admin_user}' created with temporary password.")
                print("!!! PLEASE CHANGE THE DEFAULT ADMIN PASSWORD IMMEDIATELY via the Admin Panel !!!")
            except mysql.connector.IntegrityError:
                 print(f"Admin user '{default_admin_user}' might already exist.")
            except Exception as insert_err:
                 print(f"Error inserting default admin user: {insert_err}")
                 conn.rollback()


        cursor.close()
        conn.close()
        print("Database initialization complete.")
    except mysql.connector.Error as err:
        print(f"Database Initialization Error: {err}")
    except Exception as e:
        print(f"An unexpected error occurred during DB init: {e}")

