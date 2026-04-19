"""
ZATCA Onboarding View
Handles the complete onboarding flow from OTP entry to Production CSID
"""

import logging
from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.utils.translation import gettext as _

from invoicing.models import ZatcaConfig
from invoicing.forms import OtpForm
from invoicing.services.zatca_onboarding_service import run_simulation_onboarding

logger = logging.getLogger(__name__)


@login_required
def onboarding_view(request):
    """
    ZATCA E-Invoicing Onboarding Entry Point
    
    Flow:
    1. User enters OTP from ZATCA portal
    2. System generates CSR and gets Compliance CSID
    3. System submits 3 compliance invoices
    4. System gets Production CSID
    5. Onboarding complete → Ready for production
    """
    
    salon = getattr(request, "tenant", None)
    
    if salon is None:
        messages.error(request, _("Tenant not detected."))
        return redirect("/")
    
    # Get latest config (ordered by ID descending)
    config = ZatcaConfig.objects.filter(is_active=True).order_by("-id").first()
    
    # -------------------------------------------------------------------------
    # CASE 1: Fully Onboarded (Production CSID received)
    # -------------------------------------------------------------------------
    if config and config.onboarding_status == "approved":
        logger.info(f"Salon {salon.id} already fully onboarded")
        
        return render(
            request,
            "invoicing/onboarding_template.html",
            {
                "form": OtpForm(),
                "config": config,
                "status": "approved",
                "message": _("✅ ZATCA onboarding completed successfully!"),
                "show_production_details": True,
            },
        )
    
    # -------------------------------------------------------------------------
    # CASE 2: Onboarding in Progress
    # -------------------------------------------------------------------------
    if config and config.onboarding_status in [
        "otp_received",
        "csr_generated",
        "submitted",
        "processing"
    ]:
        logger.info(f"Salon {salon.id} onboarding in progress: {config.onboarding_status}")
        
        return render(
            request,
            "invoicing/onboarding_template.html",
            {
                "form": OtpForm(),
                "config": config,
                "status": config.onboarding_status,
                "message": _(f"Onboarding in progress: {config.onboarding_status}"),
            },
        )
    
    # -------------------------------------------------------------------------
    # CASE 3: Onboarding Failed (show error and allow retry)
    # -------------------------------------------------------------------------
    if config and config.onboarding_status in [
        "compliance_failed",
        "production_csid_failed",
        "failed"
    ]:
        logger.warning(f"Salon {salon.id} previous onboarding failed: {config.last_error}")
        
        if request.method == "GET":
            return render(
                request,
                "invoicing/onboarding_template.html",
                {
                    "form": OtpForm(),
                    "config": config,
                    "status": config.onboarding_status,
                    "error": config.last_error,
                    "message": _("⚠️ Previous onboarding failed. Please try again with a new OTP."),
                },
            )
    
    # -------------------------------------------------------------------------
    # CASE 4: New OTP Submission (Start Onboarding)
    # -------------------------------------------------------------------------
    if request.method == "POST":
        form = OtpForm(request.POST)
        
        if form.is_valid():
            otp = form.cleaned_data["otp"].strip()
            
            logger.info(f"="*70)
            logger.info(f"Starting ZATCA onboarding for salon: {salon.name} (ID: {salon.id})")
            logger.info(f"="*70)
            
            try:
                # Run the complete onboarding flow
                result = run_simulation_onboarding(request, otp)
                
                if result['success'] and result['status'] == 'approved':
                    logger.info(f"✅ Onboarding completed successfully for salon {salon.id}")
                    
                    messages.success(
                        request,
                        _(
                            "🎉 ZATCA onboarding completed successfully! "
                            "You can now generate compliant e-invoices."
                        )
                    )
                    
                    # Redirect to show success page
                    return redirect("onboarding")
                else:
                    logger.error(f"Onboarding completed but status is not approved: {result}")
                    messages.error(
                        request,
                        _("Onboarding completed but approval status is unclear. Please check logs.")
                    )
            
            except Exception as e:
                logger.error(f"❌ Onboarding failed for salon {salon.id}: {e}", exc_info=True)
                
                messages.error(
                    request,
                    _("Onboarding failed: ") + str(e)
                )
                
                # Update config with error
                if config:
                    config.last_error = str(e)
                    config.onboarding_status = "failed"
                    config.save()
        
        else:
            messages.error(request, _("Invalid OTP input. Please enter a valid 6-digit code."))
    
    # -------------------------------------------------------------------------
    # CASE 5: Initial Page Load (Show OTP Form)
    # -------------------------------------------------------------------------
    else:
        form = OtpForm(initial={"otp": config.otp if config else ""})
    
    return render(
        request,
        "invoicing/onboarding_template.html",
        {
            "form": form,
            "config": config,
            "status": "initial",
            "message": _("Enter your OTP from ZATCA portal to begin onboarding."),
        },
    )


# ============================================================================
# OPTIONAL: Admin/Debug Views for Checking Status
# ============================================================================

@login_required
def onboarding_status(request):
    """
    View to check detailed onboarding status (for debugging)
    """
    
    salon = getattr(request, "tenant", None)
    if not salon:
        return redirect("/")
    
    config = ZatcaConfig.objects.filter(is_active=True).order_by("-id").first()
    
    if not config:
        return render(request, "invoicing/onboarding_status.html", {
            "status": "not_started",
            "message": "No onboarding configuration found"
        })
    
    status_details = {
        "status": config.onboarding_status,
        "device_id": config.device_id,
        "compliance_request_id": config.compliance_request_id,
        "has_compliance_csid": bool(config.csid),
        "has_production_csid": bool(config.production_csid),
        "last_error": config.last_error,
        "created_at": config.created_at,
        "updated_at": config.updated_at,
    }
    
    # Mask sensitive data
    if config.csid:
        status_details["csid_preview"] = config.csid[:20] + "..."
    if config.production_csid:
        status_details["production_csid_preview"] = config.production_csid[:20] + "..."
    
    return render(request, "invoicing/onboarding_status.html", {
        "config": config,
        "status_details": status_details,
    })


@login_required
def reset_onboarding(request):
    """
    Reset onboarding (for testing/debugging only)
    """
    
    if request.method == "POST":
        salon = getattr(request, "tenant", None)
        if not salon:
            return redirect("/")
        
        # Mark all existing configs as inactive
        ZatcaConfig.objects.filter(is_active=True).update(is_active=False)
        
        logger.info(f"Onboarding reset for salon {salon.id}")
        messages.success(request, _("Onboarding reset successfully. You can start fresh."))
    
    return redirect("onboarding")