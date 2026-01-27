"""
Email Tools - Send emails with permission system
"""
import smtplib
import logging
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from typing import Dict, Any

logger = logging.getLogger(__name__)

class EmailTool:
    def __init__(self, permissions: Dict[str, Any]):
        self.permissions = permissions
        self.email_config = permissions.get("email_config", {})
        self.allowed_recipients = permissions.get("allowed_email_recipients", [])
        self.email_enabled = permissions.get("email_enabled", False)
        
        # SMTP Configuration
        self.smtp_server = self.email_config.get("smtp_server", "")
        self.smtp_port = self.email_config.get("smtp_port", 587)
        self.sender_email = self.email_config.get("sender_email", "")
        self.sender_password = self.email_config.get("sender_password", "")
        self.sender_name = self.email_config.get("sender_name", "AI Agent")

    def _check_permission(self, recipient: str) -> bool:
        """Check if recipient is in allowed list"""
        if not self.email_enabled:
            logger.warning("Email functionality is disabled in permissions")
            return False
        
        if not self.allowed_recipients:
            logger.warning("No allowed email recipients configured")
            return False
        
        # Check if recipient matches allowed list (exact match or wildcard domain)
        for allowed in self.allowed_recipients:
            if allowed == "*" or allowed == recipient or allowed.startswith("@") and recipient.endswith(allowed):
                return True
        
        logger.warning(f"Recipient {recipient} not in allowed list")
        return False

    def _validate_email(self, email: str) -> bool:
        """Basic email validation"""
        if "@" not in email or "." not in email.split("@")[1]:
            return False
        return True

    def send_email(self, recipient: str, subject: str, body: str, html_body: str = None) -> Dict[str, Any]:
        """Send an email with permission checks"""
        
        # Validate email format
        if not self._validate_email(recipient):
            return {"success": False, "error": f"Invalid email format: {recipient}"}
        
        # Check permissions
        if not self._check_permission(recipient):
            return {
                "success": False,
                "error": f"Not authorized to send email to {recipient}. Update permissions.json to allow this recipient."
            }
        
        # Check configuration
        if not all([self.smtp_server, self.sender_email, self.sender_password]):
            return {
                "success": False,
                "error": "Email configuration incomplete. Check email_config in permissions.json"
            }
        
        try:
            # Create message
            msg = MIMEMultipart('alternative')
            msg['From'] = f"{self.sender_name} <{self.sender_email}>"
            msg['To'] = recipient
            msg['Subject'] = subject
            
            # Attach text body
            text_part = MIMEText(body, 'plain')
            msg.attach(text_part)
            
            # Attach HTML body if provided
            if html_body:
                html_part = MIMEText(html_body, 'html')
                msg.attach(html_part)
            
            # Send email
            logger.info(f"Connecting to SMTP server {self.smtp_server}:{self.smtp_port}")
            with smtplib.SMTP(self.smtp_server, self.smtp_port) as server:
                server.starttls()
                server.login(self.sender_email, self.sender_password)
                server.send_message(msg)
            
            logger.info(f"✓ Email sent to {recipient} with subject: {subject}")
            return {
                "success": True,
                "message": f"Email sent successfully to {recipient}",
                "recipient": recipient,
                "subject": subject
            }
        
        except smtplib.SMTPAuthenticationError:
            logger.error("SMTP authentication failed - check credentials in permissions.json")
            return {
                "success": False,
                "error": "SMTP authentication failed. Check your email credentials in permissions.json"
            }
        except smtplib.SMTPException as e:
            logger.error(f"SMTP error: {str(e)}")
            return {
                "success": False,
                "error": f"SMTP error: {str(e)}"
            }
        except Exception as e:
            logger.error(f"Error sending email: {str(e)}")
            return {
                "success": False,
                "error": f"Error sending email: {str(e)}"
            }

    def send_bulk_email(self, recipients: list, subject: str, body: str, html_body: str = None) -> Dict[str, Any]:
        """Send emails to multiple recipients"""
        results = []
        success_count = 0
        failed_count = 0
        
        for recipient in recipients:
            result = self.send_email(recipient, subject, body, html_body)
            results.append(result)
            if result.get("success"):
                success_count += 1
            else:
                failed_count += 1
        
        return {
            "success": failed_count == 0,
            "total": len(recipients),
            "successful": success_count,
            "failed": failed_count,
            "results": results
        }
