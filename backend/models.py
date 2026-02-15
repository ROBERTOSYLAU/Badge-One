from pydantic import BaseModel, Field, EmailStr, ConfigDict
from typing import Optional, List, Dict, Any
from datetime import datetime
from enum import Enum
import uuid

class UserRole(str, Enum):
    SUPER_ADMIN = "super_admin"
    ADMIN = "admin"
    ISSUER = "issuer"
    VIEWER = "viewer"

class BadgeStatus(str, Enum):
    ACTIVE = "active"
    EXPIRED = "expired"
    REVOKED = "revoked"
    PENDING = "pending"

class SubscriptionTier(str, Enum):
    STARTER = "starter"
    PRO = "pro"
    ENTERPRISE = "enterprise"

class PaymentStatus(str, Enum):
    PENDING = "pending"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"

# Base Models
class BaseDocument(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

# Organization Models
class Organization(BaseDocument):
    name: str
    cnpj_hash: Optional[str] = None
    description: Optional[str] = None
    logo_url: Optional[str] = None
    website: Optional[str] = None
    subscription_tier: SubscriptionTier = SubscriptionTier.STARTER
    badges_issued_this_month: int = 0
    is_active: bool = True

class OrganizationCreate(BaseModel):
    name: str
    cnpj: Optional[str] = None
    description: Optional[str] = None
    website: Optional[str] = None

class OrganizationUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    logo_url: Optional[str] = None
    website: Optional[str] = None

# Department Models
class Department(BaseDocument):
    organization_id: str
    name: str
    description: Optional[str] = None
    is_active: bool = True

class DepartmentCreate(BaseModel):
    name: str
    description: Optional[str] = None

class DepartmentUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    is_active: Optional[bool] = None

# User Models
class User(BaseDocument):
    organization_id: str
    email: EmailStr
    name: str
    password_hash: str
    role: UserRole
    department_ids: List[str] = Field(default_factory=list)
    is_active: bool = True
    last_login: Optional[datetime] = None

class UserCreate(BaseModel):
    email: EmailStr
    name: str
    password: str
    role: UserRole = UserRole.VIEWER
    department_ids: List[str] = Field(default_factory=list)

class UserUpdate(BaseModel):
    name: Optional[str] = None
    role: Optional[UserRole] = None
    department_ids: Optional[List[str]] = None
    is_active: Optional[bool] = None

class UserLogin(BaseModel):
    email: EmailStr
    password: str

class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: Dict[str, Any]

# Badge Models
class Badge(BaseDocument):
    organization_id: str
    department_id: Optional[str] = None
    holder_name: str
    holder_email: Optional[EmailStr] = None
    document_hash: str  # SHA256 hash do CPF/documento
    description: str
    badge_type: str
    issue_date: datetime
    expiration_date: Optional[datetime] = None
    status: BadgeStatus = BadgeStatus.ACTIVE
    
    # Blockchain & IPFS
    blockchain_hash: Optional[str] = None
    ipfs_url: Optional[str] = None
    ipfs_cid: Optional[str] = None
    tx_hash: Optional[str] = None
    
    # URLs
    qr_code_url: Optional[str] = None
    pdf_url: Optional[str] = None
    verification_url: Optional[str] = None
    
    # Metadata
    metadata: Dict[str, Any] = Field(default_factory=dict)
    issued_by_user_id: str
    revoked_at: Optional[datetime] = None
    revoked_by_user_id: Optional[str] = None
    revocation_reason: Optional[str] = None
    
    # Analytics
    view_count: int = 0
    scan_count: int = 0

class BadgeCreate(BaseModel):
    holder_name: str
    holder_email: Optional[EmailStr] = None
    holder_document: str  # CPF ou outro documento
    description: str
    badge_type: str
    department_id: Optional[str] = None
    expiration_date: Optional[datetime] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)

class BadgeUpdate(BaseModel):
    description: Optional[str] = None
    expiration_date: Optional[datetime] = None
    metadata: Optional[Dict[str, Any]] = None

class BadgeRevoke(BaseModel):
    revocation_reason: str

# Subscription Plan Models
class SubscriptionPlan(BaseDocument):
    tier: SubscriptionTier
    name: str
    description: str
    price_monthly: float
    badges_per_month: int  # -1 para ilimitado
    features: List[str]
    stripe_price_id: Optional[str] = None

# Payment Models
class Payment(BaseDocument):
    organization_id: str
    amount: float
    currency: str = "BRL"
    status: PaymentStatus
    stripe_session_id: Optional[str] = None
    stripe_payment_intent_id: Optional[str] = None
    subscription_tier: SubscriptionTier
    metadata: Dict[str, Any] = Field(default_factory=dict)

class PaymentCreate(BaseModel):
    subscription_tier: SubscriptionTier

# Audit Log Models
class AuditLog(BaseDocument):
    organization_id: str
    user_id: Optional[str] = None
    action: str
    resource_type: str
    resource_id: str
    details: Dict[str, Any] = Field(default_factory=dict)
    ip_address: Optional[str] = None
    user_agent: Optional[str] = None

# Public Verification Response
class BadgeVerification(BaseModel):
    valid: bool
    badge: Optional[Badge] = None
    organization_name: Optional[str] = None
    message: str
    verification_timestamp: datetime = Field(default_factory=datetime.utcnow)
    blockchain_verified: bool = False
    ipfs_accessible: bool = False