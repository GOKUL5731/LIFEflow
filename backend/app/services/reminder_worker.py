import asyncio
import time
from datetime import datetime, timedelta
from sqlalchemy.orm import Session
from app.database.session import SessionLocal
from app.models import Reminder, Task, User
from app.common.enums import TaskStatus


class ReminderWorker:
    def __init__(self, check_interval_seconds: int = 5):
        self.check_interval = check_interval_seconds
        self.running = False
        self.worker_task = None

    async def start(self):
        """Start the reminder worker background task."""
        if self.running:
            return
        
        self.running = True
        self.worker_task = asyncio.create_task(self._run_loop())
        print("Reminder worker started")

    async def stop(self):
        """Stop the reminder worker."""
        self.running = False
        if self.worker_task:
            self.worker_task.cancel()
            try:
                await self.worker_task
            except asyncio.CancelledError:
                pass
        print("Reminder worker stopped")

    async def _run_loop(self):
        """Main worker loop that checks for due reminders."""
        while self.running:
            try:
                await self._check_reminders()
            except Exception as e:
                print(f"Error in reminder worker: {e}")
            
            # Sleep for the check interval
            await asyncio.sleep(self.check_interval)

    async def _check_reminders(self):
        """Check for due reminders and process them."""
        db: Session = SessionLocal()
        try:
            now = datetime.utcnow()
            
            # Find reminders that are due and not yet sent
            due_reminders = db.query(Reminder).filter(
                Reminder.remind_at <= now,
                Reminder.status == "SCHEDULED"
            ).all()
            
            for reminder in due_reminders:
                await self._process_reminder(db, reminder)
                
            db.commit()
        finally:
            db.close()

    async def _process_reminder(self, db: Session, reminder: Reminder):
        """Process a single reminder."""
        try:
            # Mark reminder as sent
            reminder.status = "SENT"
            
            # If the reminder is linked to a task, we could also mark the task or send notification
            if reminder.task_id:
                task = db.get(Task, reminder.task_id)
                if task:
                    print(f"Reminder triggered for task: {task.title}")
                    # Here you would send actual notification (email, push, etc.)
                    # For now, we just log it
            
            print(f"Reminder processed: {reminder.id} at {datetime.utcnow()}")
            
        except Exception as e:
            print(f"Error processing reminder {reminder.id}: {e}")
            reminder.status = "FAILED"


# Global worker instance
reminder_worker = ReminderWorker(check_interval_seconds=5)


async def start_reminder_worker():
    """Start the global reminder worker."""
    await reminder_worker.start()


async def stop_reminder_worker():
    """Stop the global reminder worker."""
    await reminder_worker.stop()


# For testing purposes
async def test_reminder_system():
    """Test the reminder system with a 10-second reminder."""
    db: Session = SessionLocal()
    try:
        # Create a test user
        user = db.query(User).filter(User.email == "preview@lifeflow.example.com").first()
        if not user:
            print("Test user not found")
            return
        
        # Create a test task
        from app.tasks.service import create_task
        from app.temporal.service import understand_time
        
        # Parse "in 10 seconds"
        temporal_result = understand_time("in 10 seconds")
        due_at = temporal_result.due_at
        
        if due_at:
            task = create_task(
                db, user, 
                "Test 10-second reminder", 
                "This is a test reminder that should trigger in 10 seconds",
                due_at
            )
            print(f"Created test task with reminder at: {due_at}")
            print(f"Current time: {datetime.utcnow()}")
            print(f"Reminder should trigger in: {(due_at - datetime.utcnow()).total_seconds()} seconds")
        else:
            print("Failed to parse time for test reminder")
            
    finally:
        db.close()


if __name__ == "__main__":
    # Test the reminder system
    asyncio.run(test_reminder_system())
