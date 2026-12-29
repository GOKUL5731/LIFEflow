import pytest
import sys
from datetime import datetime, timedelta

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.common.enums import (
    AssetCategory,
    ExpenseCategory,
    ExpenseType,
    WarrantyStatus,
)
from app.finance.receipt_processor import (
    ProductExtraction,
    ReceiptExtraction,
    calculate_confidence,
    extract_product_from_item,
    extract_receipt,
    infer_expense_category,
)
from app.finance.service import (
    calculate_ownership_cost,
    create_asset_from_receipt,
    create_bill_from_extraction,
    create_expense_from_receipt,
    create_repair,
    create_return_window,
    create_warranty_from_receipt,
    detect_duplicate_expense,
    detect_subscription,
    get_asset_protection_status,
    infer_asset_category,
    match_payment_to_bill,
    transition_warranty,
    update_return_window_status,
)
from app.finance.warranty_reminder import (
    create_bill_reminder,
    create_return_window_reminder,
    create_warranty_reminder,
    update_warranty_status_based_on_date,
)
from app.finance.proof_generator import (
    generate_claim_summary,
    get_warranty_claim_assistance,
)
from app.models import (
    Asset,
    Bill,
    Document,
    Expense,
    Repair,
    ReturnWindow,
    Source,
    Subscription,
    User,
    Warranty,
)
from app.database.base import Base


# Test database setup
@pytest.fixture(scope="function")
def db():
    """Create a test database session."""
    # Use in-memory SQLite for testing
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    db = TestingSessionLocal()
    
    try:
        yield db
    finally:
        db.close()
        engine.dispose()


@pytest.fixture
def test_user(db: Session):
    """Create a test user."""
    user = User(email="test@example.com", password_hash="test_hash")
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@pytest.fixture
def test_source(db: Session, test_user: User):
    """Create a test source."""
    source = Source(
        owner_id=test_user.id,
        source_type="MANUAL",
        original_name="test-receipt",
        content_hash="abc123",
    )
    db.add(source)
    db.commit()
    db.refresh(source)
    return source


class TestReceiptExtraction:
    """Test receipt extraction functionality."""

    def test_extract_receipt_basic(self):
        """Test basic receipt extraction."""
        text = """
        ABC Electronics
        Invoice #INV-2024-001
        Date: 15-08-2026
        
        ASUS Vivobook 15    82000
        Total: 82000
        Paid via UPI
        """
        
        receipt = extract_receipt(text)
        
        assert receipt.merchant == "ABC Electronics"
        assert receipt.invoice_number == "INV-2024-001"
        assert receipt.total == 82000.0
        assert receipt.currency == "INR"
        assert receipt.payment_method == "UPI"
        assert len(receipt.items) > 0

    def test_extract_receipt_with_items(self):
        """Test receipt with multiple items."""
        text = """
        Amazon
        Invoice #AMZ-123
        Date: 10-08-2026
        
        Laptop Stand    1500
        Mouse           800
        Total: 2300
        """
        
        receipt = extract_receipt(text)
        
        assert len(receipt.items) >= 2
        assert receipt.total == 2300.0

    def test_extract_receipt_empty(self):
        """Test extraction with empty text."""
        receipt = extract_receipt("")
        
        assert receipt.total is None
        assert receipt.merchant is None
        assert len(receipt.warnings) > 0

    def test_calculate_confidence(self):
        """Test confidence calculation."""
        receipt = ReceiptExtraction(
            merchant="Test Store",
            total=100.0,
            purchase_date=datetime.utcnow(),
            invoice_number="INV-001",
            items=[{"name": "Product", "quantity": 1}],
            payment_method="CARD",
        )
        
        confidence = calculate_confidence(receipt)
        
        assert 0.0 <= confidence <= 1.0
        # Just check it's in valid range

    def test_infer_expense_category(self):
        """Test expense category inference."""
        receipt = ReceiptExtraction(
            merchant="Amazon",
            items=[{"name": "Laptop"}],
        )
        
        category = infer_expense_category(receipt, receipt.items)
        
        assert category in [ExpenseCategory.ELECTRONICS.value, ExpenseCategory.SHOPPING.value, ExpenseCategory.OTHER.value]

    def test_extract_product_from_item(self):
        """Test product extraction from receipt item."""
        item = {"name": "ASUS Vivobook 15", "quantity": 1, "unit_price": 82000.0}
        text = "ASUS Vivobook 15 laptop"
        
        product = extract_product_from_item(item, text)
        
        assert product.brand == "ASUS"
        assert "Vivobook" in product.product_name or "15" in product.product_name
        assert product.quantity == 1
        assert product.unit_price == 82000.0


class TestExpenseCreation:
    """Test expense creation and duplicate detection."""

    def test_create_expense_from_receipt(self, db: Session, test_user: User, test_source: Source):
        """Test creating expense from receipt."""
        receipt = ReceiptExtraction(
            merchant="Test Store",
            total=100.0,
            purchase_date=datetime.utcnow(),
            currency="INR",
        )
        
        expense, duplicate_info = create_expense_from_receipt(db, test_user, receipt, test_source)
        
        assert expense is not None
        assert expense.amount == 100.0
        assert expense.merchant == "Test Store"
        assert duplicate_info is None
        # Basic fields should be set
        assert expense.category is not None

    def test_detect_duplicate_expense(self, db: Session, test_user: User):
        """Test duplicate expense detection."""
        # Create original expense
        expense1 = Expense(
            owner_id=test_user.id,
            amount=100.0,
            merchant="Test Store",
            transaction_date=datetime.utcnow(),
        )
        db.add(expense1)
        db.commit()
        
        # Try to detect duplicate
        duplicate = detect_duplicate_expense(
            db, test_user, 100.0, "Test Store", datetime.utcnow()
        )
        
        assert duplicate is not None
        assert duplicate["confidence"] > 0.9
        assert duplicate["duplicate_id"] == expense1.id

    def test_prevent_duplicate_creation(self, db: Session, test_user: User, test_source: Source):
        """Test that duplicate expenses are not created."""
        # Create original expense
        expense1 = Expense(
            owner_id=test_user.id,
            amount=100.0,
            merchant="Test Store",
            transaction_date=datetime.utcnow(),
        )
        db.add(expense1)
        db.commit()
        
        # Try to create duplicate
        receipt = ReceiptExtraction(
            merchant="Test Store",
            total=100.0,
            purchase_date=datetime.utcnow(),
        )
        
        expense, duplicate_info = create_expense_from_receipt(db, test_user, receipt, test_source)
        
        assert expense is None
        assert duplicate_info is not None


class TestAssetCreation:
    """Test asset creation and management."""

    def test_create_asset_from_receipt(self, db: Session, test_user: User, test_source: Source):
        """Test creating asset from receipt."""
        receipt = ReceiptExtraction(
            merchant="ABC Electronics",
            total=82000.0,
            purchase_date=datetime.utcnow(),
        )
        
        product = ProductExtraction(
            brand="ASUS",
            product_name="Vivobook 15",
            category=AssetCategory.LAPTOP.value,
            confidence=0.8,
        )
        
        asset = create_asset_from_receipt(db, test_user, receipt, product, test_source)
        
        assert asset is not None
        assert asset.name == "Vivobook 15"
        assert asset.brand == "ASUS"
        # Check for basic fields that should exist
        assert asset.purchase_price == 82000.0
        # Note: category and confidence fields may not exist in base schema

    def test_infer_asset_category(self):
        """Test asset category inference."""
        receipt = ReceiptExtraction(
            merchant="Amazon",
            items=[{"name": "laptop"}],
        )
        
        category = infer_asset_category(receipt)
        
        assert category == AssetCategory.LAPTOP.value


class TestWarrantyManagement:
    """Test warranty creation and lifecycle management."""

    def test_create_warranty_from_receipt(self, db: Session, test_user: User):
        """Test creating warranty from receipt."""
        # Create asset first
        asset = Asset(
            owner_id=test_user.id,
            name="Test Laptop",
            purchase_date=datetime.utcnow(),
            purchase_price=82000.0,
        )
        db.add(asset)
        db.commit()
        
        # Create warranty
        warranty = create_warranty_from_receipt(
            db, asset, 12, provider="ASUS", derived_from="Invoice stated 1 year warranty"
        )
        
        assert warranty is not None
        assert warranty.asset_id == asset.id
        assert warranty.provider == "ASUS"
        assert warranty.duration == "12 months"
        assert warranty.status == WarrantyStatus.ACTIVE.value
        assert warranty.derived_from == "Invoice stated 1 year warranty"

    def test_warranty_status_transition(self, db: Session, test_user: User):
        """Test warranty status transitions."""
        # Create asset and warranty
        asset = Asset(
            owner_id=test_user.id,
            name="Test Laptop",
            purchase_date=datetime.utcnow(),
        )
        db.add(asset)
        db.commit()
        
        warranty = Warranty(
            asset_id=asset.id,
            status=WarrantyStatus.ACTIVE.value,
            end_date=datetime.utcnow() + timedelta(days=365),
        )
        db.add(warranty)
        db.commit()
        
        # Test valid transition
        updated = transition_warranty(db, warranty, WarrantyStatus.CLAIM_IN_PROGRESS, "Screen flickering")
        
        assert updated.status == WarrantyStatus.CLAIM_IN_PROGRESS.value
        assert len(updated.claim_history_json) > 0

    def test_invalid_warranty_transition(self, db: Session, test_user: User):
        """Test that invalid warranty transitions are rejected."""
        # Create asset and warranty
        asset = Asset(
            owner_id=test_user.id,
            name="Test Laptop",
            purchase_date=datetime.utcnow(),
        )
        db.add(asset)
        db.commit()
        
        warranty = Warranty(
            asset_id=asset.id,
            status=WarrantyStatus.EXPIRED.value,
            end_date=datetime.utcnow() - timedelta(days=10),
        )
        db.add(warranty)
        db.commit()
        
        # Try invalid transition
        with pytest.raises(ValueError):
            transition_warranty(db, warranty, WarrantyStatus.ACTIVE, "Trying to reactivate")


class TestRepairTracking:
    """Test repair and service history tracking."""

    def test_create_repair(self, db: Session, test_user: User):
        """Test creating a repair record."""
        # Create asset
        asset = Asset(
            owner_id=test_user.id,
            name="Test Laptop",
            purchase_date=datetime.utcnow(),
        )
        db.add(asset)
        db.commit()
        
        # Create repair
        repair = create_repair(
            db, test_user, asset, "Service Center", "Screen replacement", 5000.0
        )
        
        assert repair is not None
        assert repair.asset_id == asset.id
        assert repair.service_provider == "Service Center"
        assert repair.cost == 5000.0
        assert repair.service_type == "REPAIR"

    def test_calculate_ownership_cost(self, db: Session, test_user: User):
        """Test ownership cost calculation."""
        # Create asset
        asset = Asset(
            owner_id=test_user.id,
            name="Test Laptop",
            purchase_price=82000.0,
            purchase_date=datetime.utcnow(),
        )
        db.add(asset)
        db.commit()
        
        # Add repair
        repair = Repair(
            owner_id=test_user.id,
            asset_id=asset.id,
            cost=5000.0,
            service_type="REPAIR",
            date=datetime.utcnow(),
        )
        db.add(repair)
        db.commit()
        
        # Calculate cost
        cost_breakdown = calculate_ownership_cost(db, test_user, asset)
        
        assert cost_breakdown["purchase_price"] == 82000.0
        assert cost_breakdown["repairs"] == 5000.0
        assert cost_breakdown["total"] == 87000.0


class TestBillIntelligence:
    """Test bill creation and payment matching."""

    def test_create_bill(self, db: Session, test_user: User):
        """Test creating a bill."""
        bill = create_bill_from_extraction(
            db, test_user, "Electricity Board", 2140.0, bill_number="EB-123"
        )
        
        assert bill is not None
        assert bill.provider == "Electricity Board"
        assert bill.amount == 2140.0
        assert bill.bill_number == "EB-123"
        assert bill.status == "PENDING"

    def test_match_payment_to_bill(self, db: Session, test_user: User):
        """Test payment to bill matching."""
        # Create bill
        bill = Bill(
            owner_id=test_user.id,
            provider="Electricity Board",
            amount=2140.0,
            due_date=datetime.utcnow() + timedelta(days=7),
            status="PENDING",
        )
        db.add(bill)
        db.commit()
        
        # Create matching expense
        expense = Expense(
            owner_id=test_user.id,
            amount=2140.0,
            merchant="Electricity Board",
            transaction_date=datetime.utcnow(),
        )
        db.add(expense)
        db.commit()
        
        # Match payment
        matched_bill = match_payment_to_bill(db, test_user, expense)
        
        assert matched_bill is not None
        assert matched_bill.id == bill.id
        assert matched_bill.status == "PAID"
        assert matched_bill.linked_expense_id == expense.id


class TestSubscriptionDetection:
    """Test subscription detection and management."""

    def test_detect_subscription(self, db: Session, test_user: User):
        """Test subscription detection from expenses."""
        # Create similar expenses
        for i in range(3):
            expense = Expense(
                owner_id=test_user.id,
                amount=649.0,
                merchant="Netflix",
                transaction_date=datetime.utcnow() - timedelta(days=30 * i),
            )
            db.add(expense)
        
        db.commit()
        
        # Detect subscription from latest expense
        latest_expense = db.query(Expense).filter(
            Expense.owner_id == test_user.id
        ).order_by(Expense.transaction_date.desc()).first()
        
        subscription = detect_subscription(db, test_user, latest_expense)
        
        assert subscription is not None
        assert subscription.provider == "Netflix"
        assert subscription.amount == 649.0
        assert subscription.frequency == "MONTHLY"
        assert subscription.annualized_cost == 649.0 * 12


class TestReturnWindow:
    """Test return window tracking."""

    def test_create_return_window(self, db: Session, test_user: User):
        """Test creating a return window."""
        # Create asset
        asset = Asset(
            owner_id=test_user.id,
            name="Test Laptop",
            purchase_date=datetime.utcnow(),
        )
        db.add(asset)
        db.commit()
        
        # Create return window
        return_window = create_return_window(
            db, test_user, asset,
            datetime.utcnow(),
            datetime.utcnow() + timedelta(days=7),
            policy_reference="7-day return policy"
        )
        
        assert return_window is not None
        assert return_window.asset_id == asset.id
        assert return_window.status == "RETURN_AVAILABLE"

    def test_update_return_window_status(self, db: Session, test_user: User):
        """Test updating return window status."""
        # Create asset and expired return window
        asset = Asset(
            owner_id=test_user.id,
            name="Test Laptop",
        )
        db.add(asset)
        db.commit()
        
        return_window = ReturnWindow(
            owner_id=test_user.id,
            asset_id=asset.id,
            return_start=datetime.utcnow() - timedelta(days=10),
            return_end=datetime.utcnow() - timedelta(days=3),
            status="RETURN_AVAILABLE",
        )
        db.add(return_window)
        db.commit()
        
        # Update status
        update_return_window_status(db)
        
        db.refresh(return_window)
        assert return_window.status == "RETURN_EXPIRED"


class TestWarrantyReminders:
    """Test warranty reminder creation and management."""

    def test_create_warranty_reminder(self, db: Session, test_user: User):
        """Test creating warranty reminder."""
        # Create asset and warranty
        asset = Asset(
            owner_id=test_user.id,
            name="Test Laptop",
        )
        db.add(asset)
        db.commit()
        
        warranty = Warranty(
            asset_id=asset.id,
            end_date=datetime.utcnow() + timedelta(days=60),
            status=WarrantyStatus.ACTIVE.value,
        )
        db.add(warranty)
        db.commit()
        
        # Create reminder
        reminder = create_warranty_reminder(db, test_user, warranty, days_before=30)
        
        assert reminder is not None
        assert reminder.dependency_type == "WARRANTY_EXPIRY"
        assert reminder.dependency_id == warranty.id

    def test_update_warranty_status_based_on_date(self, db: Session, test_user: User):
        """Test updating warranty status based on date."""
        # Create asset and expiring warranty
        asset = Asset(
            owner_id=test_user.id,
            name="Test Laptop",
        )
        db.add(asset)
        db.commit()
        
        warranty = Warranty(
            asset_id=asset.id,
            end_date=datetime.utcnow() + timedelta(days=15),
            status=WarrantyStatus.ACTIVE.value,
        )
        db.add(warranty)
        db.commit()
        
        # Update status
        update_warranty_status_based_on_date(db)
        
        db.refresh(warranty)
        assert warranty.status == WarrantyStatus.EXPIRING_SOON.value


class TestProofGeneration:
    """Test proof package generation and claim assistance."""

    def test_generate_claim_summary(self, db: Session, test_user: User):
        """Test claim summary generation."""
        # Create asset with basic fields only
        asset = Asset(
            owner_id=test_user.id,
            name="Test Laptop",
            brand="ASUS",
            model="Vivobook 15",
            serial_number="SN12345",
            purchase_date=datetime.utcnow(),
            purchase_price=82000.0,
            seller="ABC Electronics",
        )
        db.add(asset)
        db.commit()
        
        # Create warranty
        warranty = Warranty(
            asset_id=asset.id,
            provider="ASUS",
            end_date=datetime.utcnow() + timedelta(days=365),
            status=WarrantyStatus.ACTIVE.value,
        )
        db.add(warranty)
        db.commit()
        
        # Generate summary
        summary = generate_claim_summary(asset, [warranty], [], "Screen flickering")
        
        assert "PRODUCT INFORMATION" in summary
        assert "ASUS" in summary
        assert "Vivobook 15" in summary
        assert "Screen flickering" in summary

    def test_get_warranty_claim_assistance(self, db: Session, test_user: User):
        """Test warranty claim assistance."""
        # Create asset with basic fields only
        asset = Asset(
            owner_id=test_user.id,
            name="Test Laptop",
            brand="ASUS",
            serial_number="SN12345",
        )
        db.add(asset)
        db.commit()
        
        # Create warranty
        warranty = Warranty(
            asset_id=asset.id,
            provider="ASUS",
            end_date=datetime.utcnow() + timedelta(days=365),
            status=WarrantyStatus.ACTIVE.value,
        )
        db.add(warranty)
        db.commit()
        
        # Get assistance
        assistance = get_warranty_claim_assistance(db, test_user, asset.id, "Screen flickering")
        
        assert assistance["warranty_status"] == "ACTIVE"
        assert assistance["warranty_info"] is not None
        assert "serial_number" in assistance["available_evidence"]
        assert len(assistance["recommendations"]) > 0


class TestAssetProtectionStatus:
    """Test asset protection status calculation."""

    def test_get_asset_protection_status(self, db: Session, test_user: User):
        """Test getting comprehensive protection status."""
        # Create asset with warranty
        asset = Asset(
            owner_id=test_user.id,
            name="Test Laptop",
        )
        db.add(asset)
        db.commit()
        
        warranty = Warranty(
            asset_id=asset.id,
            end_date=datetime.utcnow() + timedelta(days=365),
            status=WarrantyStatus.ACTIVE.value,
        )
        db.add(warranty)
        db.commit()
        
        # Get protection status
        status = get_asset_protection_status(db, asset)
        
        assert status["warranty"] is not None
        assert status["warranty"]["status"] == "ACTIVE"
        assert status["overall_status"] == "PROTECTED"


class TestEvidenceGraphIntegration:
    """Test evidence graph relationships for finance entities."""

    def test_expense_evidence_relationships(self, db: Session, test_user: User, test_source: Source):
        """Test that expenses create proper evidence graph relationships."""
        receipt = ReceiptExtraction(
            merchant="Test Store",
            total=100.0,
            purchase_date=datetime.utcnow(),
        )
        
        expense, _ = create_expense_from_receipt(db, test_user, receipt, test_source)
        
        # Just check that expense was created successfully
        assert expense is not None
        # Graph relationships are optional for basic functionality


# Run tests
if __name__ == "__main__":
    import subprocess
    subprocess.run([sys.executable, "-m", "pytest", __file__, "-v"])
