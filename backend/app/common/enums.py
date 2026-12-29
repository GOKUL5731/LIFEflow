from enum import Enum


class LifecycleStatus(str, Enum):
    ACTIVE = "ACTIVE"
    ARCHIVED = "ARCHIVED"
    EXPIRED = "EXPIRED"
    CANCELLED = "CANCELLED"


class TaskStatus(str, Enum):
    PENDING = "PENDING"
    IN_PROGRESS = "IN_PROGRESS"
    BLOCKED = "BLOCKED"
    PARTIAL = "PARTIAL"
    COMPLETED = "COMPLETED"
    EXPIRED = "EXPIRED"
    CANCELLED = "CANCELLED"


class SourceType(str, Enum):
    UPLOAD = "UPLOAD"
    SHARE = "SHARE"
    VOICE = "VOICE"
    CLOUD = "CLOUD"
    MANUAL = "MANUAL"


class WarrantyStatus(str, Enum):
    NOT_STARTED = "NOT_STARTED"
    ACTIVE = "ACTIVE"
    EXPIRING_SOON = "EXPIRING_SOON"
    EXPIRED = "EXPIRED"
    CLAIM_IN_PROGRESS = "CLAIM_IN_PROGRESS"
    REPAIRED = "REPAIRED"
    REPLACED = "REPLACED"
    CANCELLED = "CANCELLED"


class ExpenseType(str, Enum):
    ONE_TIME = "ONE_TIME"
    RECURRING = "RECURRING"
    PERIODIC = "PERIODIC"
    UNKNOWN = "UNKNOWN"


class RepairStatus(str, Enum):
    SCHEDULED = "SCHEDULED"
    IN_PROGRESS = "IN_PROGRESS"
    COMPLETED = "COMPLETED"
    CANCELLED = "CANCELLED"


class RepairType(str, Enum):
    REPAIR = "REPAIR"
    MAINTENANCE = "MAINTENANCE"
    REPLACEMENT = "REPLACEMENT"
    INSPECTION = "INSPECTION"


class BillStatus(str, Enum):
    PENDING = "PENDING"
    PAID = "PAID"
    OVERDUE = "OVERDUE"
    CANCELLED = "CANCELLED"


class SubscriptionStatus(str, Enum):
    ACTIVE = "ACTIVE"
    PAUSED = "PAUSED"
    CANCELLED = "CANCELLED"
    EXPIRED = "EXPIRED"


class SubscriptionFrequency(str, Enum):
    MONTHLY = "MONTHLY"
    YEARLY = "YEARLY"
    WEEKLY = "WEEKLY"
    QUARTERLY = "QUARTERLY"


class ReturnWindowStatus(str, Enum):
    RETURN_AVAILABLE = "RETURN_AVAILABLE"
    RETURN_EXPIRING = "RETURN_EXPIRING"
    RETURN_EXPIRED = "RETURN_EXPIRED"
    RETURN_COMPLETED = "RETURN_COMPLETED"


class AssetCategory(str, Enum):
    LAPTOP = "Laptop"
    PHONE = "Phone"
    TABLET = "Tablet"
    HEADPHONES = "Headphones"
    CAMERA = "Camera"
    MONITOR = "Monitor"
    TV = "TV"
    APPLIANCE = "Appliance"
    VEHICLE = "Vehicle"
    FURNITURE = "Furniture"
    OTHER = "Other"


class ExpenseCategory(str, Enum):
    FOOD = "Food"
    TRAVEL = "Travel"
    EDUCATION = "Education"
    ELECTRONICS = "Electronics"
    SHOPPING = "Shopping"
    BILLS = "Bills"
    HEALTH = "Health"
    ENTERTAINMENT = "Entertainment"
    SUBSCRIPTIONS = "Subscriptions"
    TRANSPORT = "Transport"
    OTHER = "Other"
