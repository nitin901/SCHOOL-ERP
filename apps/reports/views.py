from datetime import timedelta
from decimal import Decimal
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.cache import cache
from django.core.exceptions import PermissionDenied
from django.db.models import Avg, Count, Q, Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from apps.accounts.models import UserRole
from apps.academics.models import SchoolClass, Subject
from apps.admissions.models import AdmissionApplication
from apps.attendance.models import AttendanceStatus, StudentAttendance
from apps.audit.models import AuditLog
from apps.employees.models import EmployeeProfile
from apps.examinations.models import Exam, ExamResult
from apps.fees.models import StudentFee
from apps.homework.models import Homework, StudyMaterial
from apps.inventory.models import PurchaseRecord
from apps.library.models import Book
from apps.notifications.models import Announcement
from apps.parents.models import ParentProfile
from apps.payments.models import PaymentTransaction, Refund
from apps.payroll.models import PayrollRecord
from apps.students.models import Student
from apps.teachers.models import SubjectAllocation, TeacherLeave, TeacherProfile
from apps.timetable.models import TimetableEntry
from apps.website_cms.forms import (
    NewsArticleForm,
    SchoolEventForm,
    SchoolSiteSettingsForm,
    WebsitePageForm,
)
from apps.website_cms.models import (
    AdmissionEnquiry,
    ContactMessage,
    NewsArticle,
    SchoolEvent,
    SchoolSiteSettings,
    WebsitePage,
)
from .exports import export_queryset_to_excel


@login_required
def admin_dashboard(request):
    if not request.user.is_admin_role:
        raise PermissionDenied()

    today = timezone.localdate()
    month_start = today.replace(day=1)

    fee_collected = PaymentTransaction.objects.filter(status=PaymentTransaction.Status.SUCCESS).aggregate(total=Sum("amount"))["total"] or Decimal("0.00")
    monthly_revenue = PaymentTransaction.objects.filter(status=PaymentTransaction.Status.SUCCESS, paid_at__date__gte=month_start).aggregate(total=Sum("amount"))["total"] or Decimal("0.00")
    pending_fees_qs = StudentFee.objects.exclude(status__in=[StudentFee.Status.PAID, StudentFee.Status.WAIVED])
    pending_fees = sum((f.balance_due for f in pending_fees_qs), Decimal("0.00"))
    payroll_exp = PayrollRecord.objects.filter(status=PayrollRecord.Status.PAID).aggregate(total=Sum("net_salary"))["total"] or Decimal("0.00")
    inv_exp = PurchaseRecord.objects.aggregate(total=Sum("total_cost"))["total"] or Decimal("0.00")

    att_today_total = StudentAttendance.objects.filter(date=today).count()
    att_today_present = StudentAttendance.objects.filter(date=today, status=AttendanceStatus.PRESENT).count()

    context = {
        "total_students": Student.objects.filter(status=Student.Status.ACTIVE).count(),
        "total_teachers": TeacherProfile.objects.count(),
        "total_employees": EmployeeProfile.objects.count(),
        "total_classes": SchoolClass.objects.count(),
        "new_admissions": AdmissionApplication.objects.filter(status__in=["SUBMITTED", "UNDER_REVIEW"]).count(),
        "att_today_present": att_today_present,
        "att_today_total": att_today_total,
        "fee_collected": fee_collected,
        "pending_fees": pending_fees,
        "monthly_revenue": monthly_revenue,
        "total_expenses": payroll_exp + inv_exp,
        "exam_avg_pct": ExamResult.objects.aggregate(avg=Avg("percentage"))["avg"] or 0,
        "recent_activities": AuditLog.objects.select_related("user")[:10],
        "announcements": Announcement.objects.all()[:5],
    }
    return render(request, "erp/dashboards/admin_dashboard.html", context)


@login_required
def principal_dashboard(request):
    if request.user.role not in (UserRole.PRINCIPAL, UserRole.VICE_PRINCIPAL, UserRole.SUPER_ADMIN, UserRole.SCHOOL_ADMIN):
        raise PermissionDenied()

    today = timezone.localdate()
    context = {
        "total_students": Student.objects.filter(status=Student.Status.ACTIVE).count(),
        "total_teachers": TeacherProfile.objects.count(),
        "attendance_present": StudentAttendance.objects.filter(date=today, status=AttendanceStatus.PRESENT).count(),
        "attendance_total": StudentAttendance.objects.filter(date=today).count(),
        "exam_results_count": ExamResult.objects.count(),
        "exam_avg_pct": ExamResult.objects.aggregate(avg=Avg("percentage"))["avg"] or 0,
        "pending_leaves": TeacherLeave.objects.filter(status=TeacherLeave.Status.PENDING).select_related("teacher__user"),
        "announcements": Announcement.objects.all()[:5],
        "pending_admissions": AdmissionApplication.objects.filter(status="SUBMITTED").count(),
    }
    return render(request, "erp/dashboards/principal_dashboard.html", context)


@login_required
def teacher_dashboard(request):
    teacher = TeacherProfile.objects.filter(user=request.user).select_related("class_teacher_of").first()
    allocations = SubjectAllocation.objects.filter(teacher=teacher).select_related("section__school_class", "subject") if teacher else []
    timetable = TimetableEntry.objects.filter(teacher=teacher).select_related("section", "subject", "time_slot")[:10] if teacher else []
    homeworks = Homework.objects.filter(teacher=teacher).select_related("section", "subject")[:8] if teacher else []
    return render(
        request,
        "erp/dashboards/teacher_dashboard.html",
        {
            "teacher": teacher,
            "allocations": allocations,
            "timetable": timetable,
            "homeworks": homeworks,
            "announcements": Announcement.objects.all()[:5],
        },
    )


@login_required
def accountant_dashboard(request):
    if not (request.user.is_admin_role or request.user.role == UserRole.ACCOUNTANT):
        raise PermissionDenied()
    today = timezone.localdate()
    month_start = today.replace(day=1)
    transactions = PaymentTransaction.objects.select_related("student_fee__student__user")[:20]
    pending_qs = StudentFee.objects.exclude(status__in=[StudentFee.Status.PAID, StudentFee.Status.WAIVED]).select_related("student__user", "fee_structure__category")
    context = {
        "total_collected": PaymentTransaction.objects.filter(status="SUCCESS").aggregate(t=Sum("amount"))["t"] or Decimal("0.00"),
        "daily_collection": PaymentTransaction.objects.filter(status="SUCCESS", paid_at__date=today).aggregate(t=Sum("amount"))["t"] or Decimal("0.00"),
        "monthly_revenue": PaymentTransaction.objects.filter(status="SUCCESS", paid_at__date__gte=month_start).aggregate(t=Sum("amount"))["t"] or Decimal("0.00"),
        "pending_total": sum((f.balance_due for f in pending_qs), Decimal("0.00")),
        "refunds_count": Refund.objects.count(),
        "transactions": transactions,
        "pending_fees": pending_qs[:15],
    }
    return render(request, "erp/dashboards/accountant_dashboard.html", context)


@login_required
def hr_dashboard(request):
    if not (request.user.is_admin_role or request.user.role == UserRole.HR_MANAGER):
        raise PermissionDenied()
    context = {
        "total_teachers": TeacherProfile.objects.count(),
        "total_employees": EmployeeProfile.objects.count(),
        "pending_leaves": TeacherLeave.objects.filter(status="PENDING").select_related("teacher__user"),
        "recent_payrolls": PayrollRecord.objects.select_related("user")[:15],
    }
    return render(request, "erp/dashboards/hr_dashboard.html", context)


@login_required
def parent_dashboard(request):
    parent = ParentProfile.objects.filter(user=request.user).first()
    children = Student.objects.filter(parent=parent).select_related("user", "current_class", "section") if parent else Student.objects.none()
    first_child = children.first()
    fees = StudentFee.objects.filter(student__in=children).select_related("student__user", "fee_structure__category") if children.exists() else []
    results = ExamResult.objects.filter(student__in=children).select_related("exam", "student__user") if children.exists() else []
    homeworks = Homework.objects.filter(section=first_child.section).select_related("subject")[:6] if first_child else []
    return render(
        request,
        "erp/dashboards/parent_dashboard.html",
        {
            "parent": parent,
            "children": children,
            "fees": fees,
            "results": results,
            "homeworks": homeworks,
            "announcements": Announcement.objects.all()[:5],
        },
    )


@login_required
def student_dashboard(request):
    student = Student.objects.filter(user=request.user).select_related("current_class", "section", "session").first()
    att_total = StudentAttendance.objects.filter(student=student).count() if student else 0
    att_present = StudentAttendance.objects.filter(student=student, status=AttendanceStatus.PRESENT).count() if student else 0
    att_pct = round((att_present / att_total) * 100, 1) if att_total else 100.0
    context = {
        "student": student,
        "att_pct": att_pct,
        "timetable": TimetableEntry.objects.filter(section=student.section).select_related("time_slot", "subject", "teacher__user") if student else [],
        "homeworks": Homework.objects.filter(section=student.section).select_related("subject")[:6] if student else [],
        "materials": StudyMaterial.objects.filter(school_class=student.current_class).select_related("subject")[:6] if student else [],
        "results": ExamResult.objects.filter(student=student).select_related("exam") if student else [],
        "fees": StudentFee.objects.filter(student=student).select_related("fee_structure__category") if student else [],
        "announcements": Announcement.objects.all()[:5],
    }
    return render(request, "erp/dashboards/student_dashboard.html", context)


@login_required
def global_search(request):
    q = request.GET.get("q", "").strip()
    students = Student.objects.filter(
        Q(user__first_name__icontains=q) | Q(user__last_name__icontains=q) | Q(admission_number__icontains=q)
    ).select_related("user", "current_class")[:10] if q else []
    books = Book.objects.filter(Q(title__icontains=q) | Q(author__icontains=q) | Q(isbn__icontains=q))[:10] if q else []
    return render(request, "erp/global_search.html", {"q": q, "students": students, "books": books})


@login_required
def export_financial_excel(request):
    if not (request.user.is_admin_role or request.user.role == UserRole.ACCOUNTANT):
        raise PermissionDenied()
    txns = PaymentTransaction.objects.select_related("student_fee__student__user")
    rows = [
        [t.receipt_number, t.student_fee.student.admission_number, t.student_fee.student.user.get_full_name(), float(t.amount), t.payment_method, t.status, str(t.created_at.date())]
        for t in txns
    ]
    return export_queryset_to_excel(
        "financial_report.xlsx",
        "Payments",
        ["Receipt No", "Admission No", "Student", "Amount", "Method", "Status", "Date"],
        rows,
    )


# --- CMS Admin Views ---
@login_required
def cms_dashboard(request):
    if not request.user.is_admin_role:
        raise PermissionDenied()
    site = SchoolSiteSettings.get_solo()
    form = SchoolSiteSettingsForm(request.POST or None, request.FILES or None, instance=site)
    if request.method == "POST" and form.is_valid():
        form.save()
        cache.delete("school_site_settings")
        messages.success(request, "Website settings updated and live on public site.")
        return redirect("reports:cms_dashboard")
    return render(
        request,
        "erp/cms/cms_dashboard.html",
        {
            "form": form,
            "pages": WebsitePage.objects.all(),
            "news": NewsArticle.objects.all()[:10],
            "events": SchoolEvent.objects.all()[:10],
            "enquiries": AdmissionEnquiry.objects.all()[:15],
            "contacts": ContactMessage.objects.all()[:15],
        },
    )


@login_required
def cms_page_edit(request, pk=None):
    if not request.user.is_admin_role:
        raise PermissionDenied()
    page = get_object_or_404(WebsitePage, pk=pk) if pk else None
    form = WebsitePageForm(request.POST or None, instance=page)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Website page saved.")
        return redirect("reports:cms_dashboard")
    return render(request, "erp/cms/cms_form.html", {"form": form, "title": "Edit Website Page" if page else "New Website Page"})


@login_required
def cms_news_create(request):
    if not request.user.is_admin_role:
        raise PermissionDenied()
    form = NewsArticleForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "News article published.")
        return redirect("reports:cms_dashboard")
    return render(request, "erp/cms/cms_form.html", {"form": form, "title": "Publish News Article"})


@login_required
def cms_event_create(request):
    if not request.user.is_admin_role:
        raise PermissionDenied()
    form = SchoolEventForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "School event added.")
        return redirect("reports:cms_dashboard")
    return render(request, "erp/cms/cms_form.html", {"form": form, "title": "Add School Event"})
