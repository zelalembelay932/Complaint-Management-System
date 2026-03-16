# complaint_management_system/notifications.py
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from twilio.rest import Client
import threading

# Email Configuration (Consider moving to config file or environment variables)
SMTP_SERVER = 'smtp.gmail.com'
SMTP_PORT = 587
SENDER_EMAIL = 'your_email@example.com'         # Replace with your Gmail address
SENDER_PASSWORD = 'your_app_specific_password'    # Replace with your Gmail app-specific password

# Twilio Configuration (Consider moving to config file or environment variables)
TWILIO_ACCOUNT_SID = 'ACxxxxxxxxxxxxxxxxxxxxxxxxxxxxx'  # Replace with your Twilio Account SID
TWILIO_AUTH_TOKEN = 'your_twilio_auth_token'       # Replace with your Twilio Auth Token
TWILIO_PHONE_NUMBER = '+1234567890'                # Replace with your Twilio phone number

def send_email_notification(recipient_email, subject, message):
    """Sends an email notification."""
    # Basic validation
    if not recipient_email or '@' not in recipient_email:
        print(f"Invalid recipient email format: {recipient_email}. Skipping email.")
        return
    if not SENDER_EMAIL or not SENDER_PASSWORD or SENDER_EMAIL == 'your_email@example.com':
        print("Email credentials not configured correctly. Skipping email notification.")
        return

    msg = MIMEMultipart()
    msg['From'] = SENDER_EMAIL
    msg['To'] = recipient_email
    msg['Subject'] = subject
    msg.attach(MIMEText(message, 'plain'))
    try:
        print(f"Attempting to send email to {recipient_email} via {SMTP_SERVER}...")
        server = smtplib.SMTP(SMTP_SERVER, SMTP_PORT)
        server.ehlo() # Identify client to ESMTP server
        server.starttls() # Secure the connection
        server.ehlo() # Re-identify client over TLS
        server.login(SENDER_EMAIL, SENDER_PASSWORD)
        server.send_message(msg)
        server.quit()
        print(f"Email sent successfully to {recipient_email}")
    except smtplib.SMTPAuthenticationError:
        print("Email authentication failed. Check sender email/password (ensure app password is used for Gmail).")
    except smtplib.SMTPServerDisconnected:
        print("SMTP server disconnected unexpectedly. Try again later.")
    except smtplib.SMTPException as e:
        print(f"An SMTP error occurred while sending email to {recipient_email}: {e}")
    except Exception as e:
        print(f"A general error occurred while sending email to {recipient_email}: {e}")


def send_sms_notification(recipient_phone, message):
    """Sends an SMS notification using Twilio."""
    # Basic validation
    if not recipient_phone or not recipient_phone.startswith('+') or len(recipient_phone) < 10: # Basic check
        print(f"Invalid recipient phone number format: {recipient_phone}. Skipping SMS.")
        return
    if not TWILIO_ACCOUNT_SID or not TWILIO_AUTH_TOKEN or not TWILIO_PHONE_NUMBER or TWILIO_ACCOUNT_SID == 'ACxxxxxxxxxxxxxxxxxxxxxxxxxxxxx':
        print("Twilio credentials not configured correctly. Skipping SMS notification.")
        return

    client = Client(TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN)
    try:
        print(f"Attempting to send SMS to {recipient_phone} via Twilio...")
        sms = client.messages.create(
            body=message,
            from_=TWILIO_PHONE_NUMBER,
            to=recipient_phone
        )
        print(f"SMS sent successfully to {recipient_phone} (SID: {sms.sid})")
    except Exception as e:
        # Twilio errors often have useful details in the exception object
        print(f"Failed to send SMS to {recipient_phone}. Twilio Error: {e}")

def notify_user_async(recipient_email, recipient_phone, first_name, complaint_id, admin_response, status):
    """Sends email and SMS notifications in background threads."""
    subject = f"Update on Your Complaint (ID: {complaint_id})"
    email_msg = (f"Hello {first_name},\n\n"
                 f"Your complaint (ID: {complaint_id}) has been updated.\n\n"
                 f"Admin Response:\n{admin_response}\n\n"
                 f"New Status: {status}\n\n"
                 f"Thank you,\nComplaint Management System")
    sms_msg = (f"Update on complaint ID {complaint_id}: Status changed to {status}. "
               f"Admin response added. Check email for details.")

    # Send notifications in separate threads to avoid blocking the request
    email_thread = threading.Thread(target=send_email_notification, args=(recipient_email, subject, email_msg))
    sms_thread = threading.Thread(target=send_sms_notification, args=(recipient_phone, sms_msg))
    email_thread.start()
    sms_thread.start()
    print(f"Notification threads started for complaint ID {complaint_id}.")

