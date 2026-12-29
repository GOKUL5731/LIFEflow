import base64
import re
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional
from dataclasses import dataclass

try:
    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import InstalledAppFlow
    from googleapiclient.discovery import build
    from googleapiclient.errors import HttpError
    GMAIL_SUPPORT = True
except ImportError:
    GMAIL_SUPPORT = False

from sqlalchemy.orm import Session
from app.models import User, Source, Task, Bill, Expense, Obligation
from app.tasks.service import create_task
from app.finance.service import create_expense, create_bill_from_extraction
from app.temporal.service import understand_time
from app.common.enums import SourceType


@dataclass
class EmailClassification:
    """Classification result for an email."""
    category: str
    priority: str
    deadline: Optional[datetime] = None
    amount: Optional[float] = None
    action_required: bool = False
    confidence: float = 0.0
    extracted_data: Dict[str, Any] = None


class EmailIntelligence:
    """Email intelligence service for Gmail integration."""
    
    SCOPES = ['https://www.googleapis.com/auth/gmail.readonly']
    
    @staticmethod
    def check_support() -> dict:
        """Check if Gmail integration is supported."""
        return {
            "gmail_support": GMAIL_SUPPORT,
            "oauth_available": GMAIL_SUPPORT,
            "operations": [
                "fetch_emails",
                "classify_email",
                "extract_deadlines",
                "extract_bills",
                "create_reminders"
            ]
        }
    
    @staticmethod
    def get_auth_url(user_id: str, client_config: dict) -> str:
        """Get OAuth authorization URL for Gmail."""
        if not GMAIL_SUPPORT:
            raise ValueError("Gmail support not available")
        
        flow = InstalledAppFlow.from_client_config(
            client_config,
            scopes=EmailIntelligence.SCOPES,
            redirect_uri='urn:ietf:wg:oauth:2.0:oob'
        )
        
        auth_url, _ = flow.authorization_url(prompt='consent')
        return auth_url
    
    @staticmethod
    def exchange_code_for_credentials(code: str, client_config: dict) -> dict:
        """Exchange OAuth code for credentials."""
        if not GMAIL_SUPPORT:
            raise ValueError("Gmail support not available")
        
        flow = InstalledAppFlow.from_client_config(
            client_config,
            scopes=EmailIntelligence.SCOPES,
            redirect_uri='urn:ietf:wg:oauth:2.0:oob'
        )
        
        flow.fetch_token(code=code)
        credentials = flow.credentials
        
        return {
            "token": credentials.token,
            "refresh_token": credentials.refresh_token,
            "token_uri": credentials.token_uri,
            "client_id": credentials.client_id,
            "client_secret": credentials.client_secret,
            "scopes": credentials.scopes,
            "expiry": credentials.expiry.isoformat() if credentials.expiry else None
        }
    
    @staticmethod
    def get_gmail_service(credentials_dict: dict):
        """Get Gmail service instance from credentials."""
        if not GMAIL_SUPPORT:
            raise ValueError("Gmail support not available")
        
        credentials = Credentials(
            token=credentials_dict.get("token"),
            refresh_token=credentials_dict.get("refresh_token"),
            token_uri=credentials_dict.get("token_uri"),
            client_id=credentials_dict.get("client_id"),
            client_secret=credentials_dict.get("client_secret"),
            scopes=credentials_dict.get("scopes"),
            expiry=credentials_dict.get("expiry")
        )
        
        service = build('gmail', 'v1', credentials=credentials)
        return service
    
    @staticmethod
    def fetch_emails(service, max_results: int = 10, query: str = "") -> List[dict]:
        """Fetch emails from Gmail."""
        try:
            results = service.users().messages().list(
                userId='me',
                maxResults=max_results,
                q=query
            ).execute()
            
            messages = results.get('messages', [])
            
            emails = []
            for message in messages:
                msg = service.users().messages().get(
                    userId='me',
                    id=message['id'],
                    format='full'
                ).execute()
                
                email_data = EmailIntelligence._parse_email_message(msg)
                emails.append(email_data)
            
            return emails
        except HttpError as error:
            print(f"Gmail API error: {error}")
            return []
    
    @staticmethod
    def _parse_email_message(message: dict) -> dict:
        """Parse Gmail message structure."""
        headers = {}
        for header in message['payload']['headers']:
            headers[header['name'].lower()] = header['value']
        
        # Extract email body
        body = ""
        if 'parts' in message['payload']:
            for part in message['payload']['parts']:
                if part['mimeType'] == 'text/plain':
                    data = part['body'].get('data')
                    if data:
                        body = base64.urlsafe_b64decode(data).decode('utf-8')
                        break
        else:
            data = message['payload']['body'].get('data')
            if data:
                body = base64.urlsafe_b64decode(data).decode('utf-8')
        
        return {
            'id': message['id'],
            'thread_id': message.get('threadId'),
            'subject': headers.get('subject', ''),
            'from': headers.get('from', ''),
            'to': headers.get('to', ''),
            'date': headers.get('date', ''),
            'body': body,
            'snippet': message.get('snippet', ''),
            'headers': headers
        }
    
    @staticmethod
    def classify_email(email: dict) -> EmailClassification:
        """Classify email into categories."""
        subject = email.get('subject', '').lower()
        body = email.get('body', '').lower()
        from_sender = email.get('from', '').lower()
        combined_text = f"{subject} {body} {from_sender}"
        
        classification = EmailClassification(
            category="INFORMATION",
            priority="LOW",
            action_required=False,
            confidence=0.5,
            extracted_data={}
        )
        
        # High priority categories
        if any(word in combined_text for word in ['deadline', 'due', 'urgent', 'important', 'action required']):
            classification.category = "DEADLINE"
            classification.priority = "HIGH"
            classification.action_required = True
            classification.confidence = 0.8
            
            # Try to extract deadline
            temporal_result = understand_time(combined_text)
            if temporal_result.due_at:
                classification.deadline = temporal_result.due_at
                classification.extracted_data['deadline'] = temporal_result.due_at.isoformat()
        
        elif any(word in combined_text for word in ['invoice', 'bill', 'payment', 'receipt', 'transaction']):
            classification.category = "PAYMENT"
            classification.priority = "MEDIUM"
            classification.action_required = True
            classification.confidence = 0.75
            
            # Try to extract amount
            amount_match = re.search(r'(?:rs\.?|inr|₹|\$)?\s*(\d+(?:\.\d{1,2})?)', combined_text)
            if amount_match:
                classification.amount = float(amount_match.group(1))
                classification.extracted_data['amount'] = classification.amount
        
        elif any(word in combined_text for word in ['meeting', 'schedule', 'calendar', 'appointment']):
            classification.category = "MEETING"
            classification.priority = "MEDIUM"
            classification.action_required = True
            classification.confidence = 0.7
        
        elif any(word in combined_text for word in ['renewal', 'expire', 'subscription']):
            classification.category = "RENEWAL"
            classification.priority = "MEDIUM"
            classification.action_required = True
            classification.confidence = 0.7
        
        elif any(word in combined_text for word in ['warranty', 'guarantee', 'protection']):
            classification.category = "WARRANTY"
            classification.priority = "MEDIUM"
            classification.action_required = False
            classification.confidence = 0.6
        
        elif any(word in combined_text for word in ['document', 'certificate', 'attachment']):
            classification.category = "DOCUMENT"
            classification.priority = "LOW"
            classification.action_required = False
            classification.confidence = 0.6
        
        # Promotional detection
        elif any(word in combined_text for word in ['offer', 'discount', 'sale', 'promo', 'deal']):
            classification.category = "PROMOTION"
            classification.priority = "LOW"
            classification.action_required = False
            classification.confidence = 0.6
        
        # Newsletter detection
        elif any(word in from_sender for word in ['newsletter', 'noreply', 'updates']):
            classification.category = "NEWSLETTER"
            classification.priority = "LOW"
            classification.action_required = False
            classification.confidence = 0.5
        
        return classification
    
    @staticmethod
    def process_email_intelligence(db: Session, user: User, email: dict, classification: EmailClassification) -> dict:
        """Process email and create appropriate actions."""
        result = {
            "email_id": email['id'],
            "classification": classification.category,
            "actions_taken": [],
            "created_objects": {}
        }
        
        # Create source
        source = Source(
            owner_id=user.id,
            source_type=SourceType.EMAIL,
            original_name=f"Email: {email['subject'][:50]}",
            content_hash=str(hash(email['id'])),
            metadata_json={
                "email_id": email['id'],
                "from": email['from'],
                "subject": email['subject'],
                "date": email['date']
            }
        )
        db.add(source)
        db.flush()
        
        # Process based on classification
        if classification.category == "DEADLINE" and classification.deadline:
            task = create_task(
                db, user,
                email['subject'][:100],
                f"From email: {email['from']}",
                classification.deadline,
                source,
                confidence=classification.confidence
            )
            result["actions_taken"].append("Created task from email deadline")
            result["created_objects"]["task_id"] = task.id
        
        elif classification.category == "PAYMENT" and classification.amount:
            # Create expense
            expense = create_expense(
                db, user,
                classification.amount,
                merchant=email['from'][:50],  # Use sender as merchant
                category="bills"
            )
            result["actions_taken"].append("Created expense from email")
            result["created_objects"]["expense_id"] = expense.id
            
            # If it looks like a bill, create bill too
            if 'bill' in email['subject'].lower() or 'invoice' in email['subject'].lower():
                bill = create_bill_from_extraction(
                    db, user,
                    provider=email['from'][:50],
                    amount=classification.amount,
                    bill_number=None,
                    due_date=classification.deadline,
                    category="utilities"
                )
                result["actions_taken"].append("Created bill from email")
                result["created_objects"]["bill_id"] = bill.id
        
        elif classification.category == "MEETING":
            result["actions_taken"].append("Email classified as meeting - no automatic action taken")
            result["recommendations"] = ["Consider adding to calendar"]
        
        elif classification.category == "RENEWAL":
            if classification.deadline:
                task = create_task(
                    db, user,
                    f"Renewal: {email['subject'][:80]}",
                    f"From email: {email['from']}",
                    classification.deadline,
                    source,
                    confidence=classification.confidence
                )
                result["actions_taken"].append("Created renewal reminder")
                result["created_objects"]["task_id"] = task.id
        
        db.commit()
        return result
    
    @staticmethod
    def scan_recent_emails(db: Session, user: User, credentials_dict: dict, days: int = 7) -> dict:
        """Scan recent emails and process them intelligently."""
        if not GMAIL_SUPPORT:
            return {"error": "Gmail support not available"}
        
        try:
            service = EmailIntelligence.get_gmail_service(credentials_dict)
            
            # Query for recent emails
            date_query = f"after:{datetime.now() - timedelta(days=days)}"
            emails = EmailIntelligence.fetch_emails(service, max_results=20, query=date_query)
            
            results = {
                "emails_scanned": len(emails),
                "classifications": [],
                "actions_taken": [],
                "errors": []
            }
            
            for email in emails:
                try:
                    classification = EmailIntelligence.classify_email(email)
                    process_result = EmailIntelligence.process_email_intelligence(db, user, email, classification)
                    
                    results["classifications"].append({
                        "email_id": email['id'],
                        "subject": email['subject'],
                        "category": classification.category,
                        "priority": classification.priority,
                        "action_required": classification.action_required
                    })
                    
                    results["actions_taken"].extend(process_result["actions_taken"])
                    
                except Exception as e:
                    results["errors"].append({
                        "email_id": email['id'],
                        "error": str(e)
                    })
            
            return results
            
        except Exception as e:
            return {"error": f"Email scan failed: {str(e)}"}