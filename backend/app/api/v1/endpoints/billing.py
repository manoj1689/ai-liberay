"""
Billing & Subscription Endpoints
"""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List
from ....core.database import get_db
from ....models.settings import (
    Subscription,
    PaymentMethod,
    Invoice,
    PlanType,
    SubscriptionStatus
)
from ....schemas.settings import (
    PlanResponse,
    CurrentPlanResponse,
    SubscriptionResponse,
    SubscribeRequest,
    CancelSubscriptionRequest,
    PaymentMethodResponse,
    AddPaymentMethodRequest,
    InvoiceResponse
)
from datetime import datetime, timedelta

router = APIRouter()

# Plan configurations
PLANS = {
    "free": {
        "id": "free",
        "name": "Free",
        "price": 0.0,
        "currency": "USD",
        "interval": "monthly",
        "features": [
            "5 AI Questions/day",
            "Basic explanations",
            "Limited subjects",
            "Community support"
        ],
        "recommended": False
    },
    "premium": {
        "id": "premium",
        "name": "Premium",
        "price": 19.0,
        "currency": "USD",
        "interval": "monthly",
        "features": [
            "100 AI Questions/day",
            "Detailed explanations",
            "All subjects",
            "Email support",
            "Progress tracking"
        ],
        "recommended": False
    },
    "premium_pro": {
        "id": "premium_pro",
        "name": "Premium Pro",
        "price": 29.0,
        "currency": "USD",
        "interval": "monthly",
        "features": [
            "Unlimited AI Questions",
            "Step-by-step Explanations",
            "Advanced Data Analysis",
            "Early access to new features",
            "Priority support"
        ],
        "recommended": True
    },
    "enterprise": {
        "id": "enterprise",
        "name": "Enterprise",
        "price": 99.0,
        "currency": "USD",
        "interval": "monthly",
        "features": [
            "Everything in Premium Pro",
            "1-on-1 AI mentorship",
            "Custom learning paths",
            "Dedicated account manager",
            "API access",
            "Team management"
        ],
        "recommended": False
    }
}


def get_or_create_subscription(db: Session, user_id: int) -> Subscription:
    """Get user subscription or create free plan"""
    sub = db.query(Subscription).filter(Subscription.user_id == user_id).first()
    if not sub:
        sub = Subscription(
            user_id=user_id,
            plan_type=PlanType.FREE,
            status=SubscriptionStatus.ACTIVE,
            price=0.0,
            current_period_start=datetime.utcnow(),
            current_period_end=datetime.utcnow() + timedelta(days=30)
        )
        db.add(sub)
        db.commit()
        db.refresh(sub)
    return sub


@router.get("/plan", response_model=CurrentPlanResponse)
async def get_current_plan(db: Session = Depends(get_db)):
    """Get current subscription plan"""
    user_id = 1  # TODO: Get from JWT

    sub = get_or_create_subscription(db, user_id)
    plan_data = PLANS.get(sub.plan_type.value, PLANS["free"])

    return {
        "plan": plan_data,
        "status": sub.status,
        "current_period_start": sub.current_period_start,
        "current_period_end": sub.current_period_end,
        "cancel_at_period_end": sub.cancel_at_period_end
    }


@router.get("/plans", response_model=List[PlanResponse])
async def get_available_plans():
    """Get all available subscription plans"""
    return list(PLANS.values())


@router.post("/subscribe")
async def subscribe_to_plan(
    data: SubscribeRequest,
    db: Session = Depends(get_db)
):
    """Subscribe to a plan or upgrade/downgrade"""
    user_id = 1  # TODO: Get from JWT

    if data.plan_id not in PLANS:
        raise HTTPException(status_code=400, detail="Invalid plan ID")

    plan = PLANS[data.plan_id]
    sub = get_or_create_subscription(db, user_id)

    # Update subscription
    sub.plan_type = PlanType(data.plan_id)
    sub.price = plan["price"]
    sub.status = SubscriptionStatus.ACTIVE
    sub.current_period_start = datetime.utcnow()
    sub.current_period_end = datetime.utcnow() + timedelta(days=30)
    sub.cancel_at_period_end = False

    # TODO: Process payment with Stripe if plan_id != "free"

    db.commit()
    db.refresh(sub)

    return {
        "success": True,
        "message": f"Successfully subscribed to {plan['name']}",
        "subscription": {
            "plan": plan["name"],
            "status": sub.status.value,
            "next_billing_date": sub.current_period_end.isoformat()
        }
    }


@router.post("/cancel")
async def cancel_subscription(
    data: CancelSubscriptionRequest,
    db: Session = Depends(get_db)
):
    """Cancel subscription (will remain active until period end)"""
    user_id = 1  # TODO: Get from JWT

    sub = db.query(Subscription).filter(Subscription.user_id == user_id).first()
    if not sub:
        raise HTTPException(status_code=404, detail="No active subscription found")

    sub.cancel_at_period_end = True

    # TODO: Store cancellation reason and feedback

    db.commit()

    return {
        "success": True,
        "message": "Subscription will be canceled at the end of the current billing period",
        "cancel_date": sub.current_period_end.isoformat()
    }


@router.get("/payment-methods", response_model=List[PaymentMethodResponse])
async def get_payment_methods(db: Session = Depends(get_db)):
    """Get all payment methods"""
    user_id = 1  # TODO: Get from JWT

    methods = db.query(PaymentMethod).filter(PaymentMethod.user_id == user_id).all()

    # If no payment methods, return mock data for demo
    if not methods:
        return [
            {
                "id": 1,
                "type": "card",
                "brand": "visa",
                "last_four": "4242",
                "expiry_month": 12,
                "expiry_year": 2026,
                "is_default": True
            },
            {
                "id": 2,
                "type": "card",
                "brand": "mastercard",
                "last_four": "8899",
                "expiry_month": 5,
                "expiry_year": 2025,
                "is_default": False
            }
        ]

    return methods


@router.post("/payment-methods")
async def add_payment_method(
    data: AddPaymentMethodRequest,
    db: Session = Depends(get_db)
):
    """Add a new payment method"""
    user_id = 1  # TODO: Get from JWT

    # TODO: Validate with Stripe and get card details

    method = PaymentMethod(
        user_id=user_id,
        brand="visa",  # Would come from Stripe
        last_four="1234",  # Would come from Stripe
        expiry_month=12,
        expiry_year=2026,
        is_default=data.set_as_default,
        stripe_payment_method_id=data.payment_method_id
    )

    if data.set_as_default:
        # Remove default from other methods
        db.query(PaymentMethod).filter(
            PaymentMethod.user_id == user_id
        ).update({"is_default": False})

    db.add(method)
    db.commit()
    db.refresh(method)

    return {
        "success": True,
        "message": "Payment method added successfully",
        "payment_method": {
            "id": method.id,
            "brand": method.brand,
            "last_four": method.last_four,
            "is_default": method.is_default
        }
    }


@router.delete("/payment-methods/{payment_method_id}")
async def remove_payment_method(
    payment_method_id: int,
    db: Session = Depends(get_db)
):
    """Remove a payment method"""
    user_id = 1  # TODO: Get from JWT

    method = db.query(PaymentMethod).filter(
        PaymentMethod.id == payment_method_id,
        PaymentMethod.user_id == user_id
    ).first()

    if not method:
        raise HTTPException(status_code=404, detail="Payment method not found")

    if method.is_default:
        raise HTTPException(
            status_code=400,
            detail="Cannot remove default payment method. Set another as default first."
        )

    db.delete(method)
    db.commit()

    return {
        "success": True,
        "message": "Payment method removed successfully"
    }


@router.post("/payment-methods/{payment_method_id}/default")
async def set_default_payment_method(
    payment_method_id: int,
    db: Session = Depends(get_db)
):
    """Set a payment method as default"""
    user_id = 1  # TODO: Get from JWT

    method = db.query(PaymentMethod).filter(
        PaymentMethod.id == payment_method_id,
        PaymentMethod.user_id == user_id
    ).first()

    if not method:
        raise HTTPException(status_code=404, detail="Payment method not found")

    # Remove default from all methods
    db.query(PaymentMethod).filter(
        PaymentMethod.user_id == user_id
    ).update({"is_default": False})

    # Set new default
    method.is_default = True
    db.commit()

    return {
        "success": True,
        "message": "Default payment method updated"
    }


@router.get("/invoices", response_model=List[InvoiceResponse])
async def get_invoices(db: Session = Depends(get_db)):
    """Get billing history / invoices"""
    user_id = 1  # TODO: Get from JWT

    invoices = db.query(Invoice).filter(Invoice.user_id == user_id).order_by(
        Invoice.created_at.desc()
    ).all()

    # If no invoices, return mock data for demo
    if not invoices:
        now = datetime.utcnow()
        return [
            {
                "id": 1,
                "invoice_number": "INV-2023-0012",
                "amount": 29.0,
                "currency": "USD",
                "status": "paid",
                "period_start": (now - timedelta(days=30)).isoformat(),
                "period_end": now.isoformat(),
                "paid_at": now.isoformat(),
                "pdf_url": "https://cdn.aiacademy.com/invoices/INV-2023-0012.pdf",
                "created_at": now.isoformat()
            },
            {
                "id": 2,
                "invoice_number": "INV-2023-0011",
                "amount": 29.0,
                "currency": "USD",
                "status": "paid",
                "period_start": (now - timedelta(days=60)).isoformat(),
                "period_end": (now - timedelta(days=30)).isoformat(),
                "paid_at": (now - timedelta(days=30)).isoformat(),
                "pdf_url": "https://cdn.aiacademy.com/invoices/INV-2023-0011.pdf",
                "created_at": (now - timedelta(days=30)).isoformat()
            },
            {
                "id": 3,
                "invoice_number": "INV-2023-0010",
                "amount": 29.0,
                "currency": "USD",
                "status": "paid",
                "period_start": (now - timedelta(days=90)).isoformat(),
                "period_end": (now - timedelta(days=60)).isoformat(),
                "paid_at": (now - timedelta(days=60)).isoformat(),
                "pdf_url": "https://cdn.aiacademy.com/invoices/INV-2023-0010.pdf",
                "created_at": (now - timedelta(days=60)).isoformat()
            }
        ]

    return invoices


@router.get("/invoices/{invoice_id}/pdf")
async def download_invoice(invoice_id: int, db: Session = Depends(get_db)):
    """Get invoice PDF download URL"""
    user_id = 1  # TODO: Get from JWT

    invoice = db.query(Invoice).filter(
        Invoice.id == invoice_id,
        Invoice.user_id == user_id
    ).first()

    if not invoice:
        raise HTTPException(status_code=404, detail="Invoice not found")

    return {
        "download_url": invoice.pdf_url or f"https://cdn.aiacademy.com/invoices/{invoice.invoice_number}.pdf",
        "expires_at": (datetime.utcnow() + timedelta(hours=1)).isoformat()
    }
