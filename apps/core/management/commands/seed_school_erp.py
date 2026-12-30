from datetime import date, time, timedelta
from decimal import Decimal
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import User, UserRole
from apps.academics.models import AcademicCalendarEvent, AcademicSession, LessonPlan, SchoolClass, Section, Subject, Syllabus
from apps.admissions.models import AdmissionApplication
from apps.attendance.models import AttendanceStatus, StaffAttendance, StudentAttendance
from apps.employees.models import EmployeeProfile
from apps.examinations.models import Exam, ExamMark, ExamResult, ExamSchedule, GradeScale
from apps.fees.models import (
    FeeCategory,
    FeeDiscount,
    FeeGroup,
    FeeHead,
    FeeStructure,
    FeeStructureItem,
    LateFeeRule,
    StudentDiscount,
    StudentFee,
)
from apps.fees.services import allocate_fee_structure_to_student, approve_student_discount, generate_installments_for_structure
from apps.homework.models import Assignment, Homework, StudyMaterial
from apps.inventory.models import InventoryCategory, InventoryItem, PurchaseRecord, Vendor
from apps.library.models import Book, BookCategory, BookIssue
from apps.notifications.models import Announcement, Circular, Notification
from apps.parents.models import ParentProfile
from apps.payments.models import FeePayment, PaymentTransaction
from apps.payments.services import confirm_fee_payment
from apps.payroll.models import PayrollRecord, SalaryStructure
from apps.students.models import Student
from apps.teachers.models import Department, SubjectAllocation, TeacherProfile
from apps.timetable.models import TimeSlot, TimetableEntry
from apps.transport.models import BusStop, Route, TransportAllocation, Vehicle
from apps.website_cms.models import (
    Achievement,
    Banner,
    GalleryItem,
    NewsArticle,
    SchoolEvent,
    SchoolSiteSettings,
    Testimonial,
    WebsitePage,
)


class Command(BaseCommand):
    help = "Seed realistic enterprise School ERP & Website CMS data for all modules."

    @transaction.atomic
    def handle(self, *args, **options):
        self.stdout.write("Seeding Aurelia International Academy ERP data...")

        # 1. Users for all 12 roles
        demo_password = "SchoolERP@2026!"
        role_users = {}
        users_spec = [
            (UserRole.SUPER_ADMIN, "superadmin@aureliaacademy.edu", "Aarav", "Mehta", True, True),
            (UserRole.SCHOOL_ADMIN, "admin@aureliaacademy.edu", "Neha", "Kapoor", True, False),
            (UserRole.PRINCIPAL, "principal@aureliaacademy.edu", "Dr. Eleanor", "Vance", False, False),
            (UserRole.VICE_PRINCIPAL, "viceprincipal@aureliaacademy.edu", "Rajesh", "Iyer", False, False),
            (UserRole.TEACHER, "teacher1@aureliaacademy.edu", "Priya", "Sharma", False, False),
            (UserRole.ACCOUNTANT, "accountant@aureliaacademy.edu", "Vikram", "Nair", False, False),
            (UserRole.HR_MANAGER, "hr@aureliaacademy.edu", "Ananya", "Rao", False, False),
            (UserRole.STUDENT, "student1@aureliaacademy.edu", "Rohan", "Verma", False, False),
            (UserRole.PARENT, "parent1@aureliaacademy.edu", "Sanjay", "Verma", False, False),
            (UserRole.LIBRARIAN, "librarian@aureliaacademy.edu", "Meera", "Joshi", False, False),
            (UserRole.TRANSPORT_MANAGER, "transport@aureliaacademy.edu", "Karan", "Singh", False, False),
            (UserRole.EXAM_CONTROLLER, "exams@aureliaacademy.edu", "Dr. Suresh", "Kulkarni", False, False),
        ]
        for role, email, first, last, is_staff, is_super in users_spec:
            u, created = User.objects.get_or_create(
                email=email,
                defaults={
                    "username": email.split("@")[0],
                    "first_name": first,
                    "last_name": last,
                    "role": role,
                    "is_staff": is_staff,
                    "is_superuser": is_super,
                    "is_active": True,
                    "is_email_verified": True,
                    "phone": "+91 9876543210",
                },
            )
            if created:
                u.set_password(demo_password)
                u.save()
            role_users[role] = u

        # Extra teachers and students
        teacher2_user, created = User.objects.get_or_create(
            email="teacher2@aureliaacademy.edu",
            defaults={
                "username": "teacher2",
                "first_name": "Marcus",
                "last_name": "Chen",
                "role": UserRole.TEACHER,
                "is_active": True,
                "is_email_verified": True,
            },
        )
        if created:
            teacher2_user.set_password(demo_password)
            teacher2_user.save()

        # 2. Academic Session, Classes, Sections, Subjects
        session, _ = AcademicSession.objects.get_or_create(
            name="2026-2027",
            defaults={"start_date": date(2026, 4, 1), "end_date": date(2027, 3, 31), "is_current": True},
        )

        # Pre-primary classes (Nursery, LKG, UKG) + Classes 1-12
        for order_idx, pre_name in [(0, "Nursery"), (0, "LKG"), (0, "UKG")]:
            SchoolClass.objects.get_or_create(
                name=pre_name,
                defaults={"numeric_order": order_idx, "description": f"Early years curriculum for {pre_name}."},
            )

        classes = []
        for idx in range(1, 13):
            legacy = SchoolClass.objects.filter(name=f"Grade {idx}").first()
            if legacy and not SchoolClass.objects.filter(name=str(idx)).exists():
                legacy.name = str(idx)
                legacy.save(update_fields=["name"])
                cls = legacy
            else:
                cls, _ = SchoolClass.objects.get_or_create(
                    name=str(idx),
                    defaults={"numeric_order": idx, "description": f"Comprehensive K-12 curriculum for Class {idx}."},
                )
            classes.append(cls)

        grade_10 = classes[9]
        sec_10_map = {}
        for idx_sec, sec_letter in enumerate(["A", "B", "C", "D", "E"], start=1):
            sec_obj, _ = Section.objects.get_or_create(
                school_class=grade_10,
                name=sec_letter,
                defaults={"capacity": 35, "room_number": f"B-20{idx_sec}"},
            )
            sec_10_map[sec_letter] = sec_obj
        sec_10a = sec_10_map["A"]
        sec_10b = sec_10_map["B"]

        subjects_data = [
            ("MATH-10", "Mathematics", Subject.SubjectType.THEORY),
            ("SCI-10", "Integrated Science", Subject.SubjectType.BOTH),
            ("ENG-10", "English Literature", Subject.SubjectType.THEORY),
            ("CS-10", "Computer Science & AI", Subject.SubjectType.BOTH),
            ("HIST-10", "World History", Subject.SubjectType.THEORY),
        ]
        subjects = []
        for code, name, stype in subjects_data:
            subj, _ = Subject.objects.get_or_create(code=code, defaults={"name": name, "subject_type": stype})
            subj.school_classes.add(grade_10)
            subjects.append(subj)

        # 3. Departments & Teachers
        dept_sci, _ = Department.objects.get_or_create(code="STEM", defaults={"name": "Science & Technology"})
        dept_hum, _ = Department.objects.get_or_create(code="HUM", defaults={"name": "Humanities & Languages"})

        t1, _ = TeacherProfile.objects.get_or_create(
            user=role_users[UserRole.TEACHER],
            defaults={
                "employee_id": "TCH-1001",
                "department": dept_sci,
                "designation": "Senior Mathematics & AI Educator",
                "qualification": "M.Sc. Mathematics, B.Ed.",
                "experience_years": 9,
                "joining_date": date(2019, 6, 15),
                "class_teacher_of": sec_10a,
                "bio": "Passionate about visual mathematics, Olympiad coaching, and applied AI.",
            },
        )
        t2, _ = TeacherProfile.objects.get_or_create(
            user=teacher2_user,
            defaults={
                "employee_id": "TCH-1002",
                "department": dept_hum,
                "designation": "Head of Computer Science",
                "qualification": "M.Tech Computer Science",
                "experience_years": 11,
                "joining_date": date(2018, 4, 1),
                "class_teacher_of": sec_10b,
                "bio": "Specializes in Python, robotics, and project-based STEM learning.",
            },
        )

        for i, subj in enumerate(subjects):
            SubjectAllocation.objects.get_or_create(
                session=session,
                section=sec_10a,
                subject=subj,
                defaults={"teacher": t1 if i % 2 == 0 else t2},
            )

        # Non-teaching Employee
        EmployeeProfile.objects.get_or_create(
            user=role_users[UserRole.ACCOUNTANT],
            defaults={
                "employee_id": "EMP-2001",
                "department": "Finance & Accounts",
                "designation": "Chief Accountant",
                "joining_date": date(2020, 1, 10),
            },
        )

        # 4. Parent & Students
        parent1, _ = ParentProfile.objects.get_or_create(
            user=role_users[UserRole.PARENT],
            defaults={
                "father_name": "Sanjay Verma",
                "mother_name": "Kavita Verma",
                "occupation": "Software Architect",
                "emergency_phone": "+91 9876500111",
                "address": "42 Emerald Heights, Whitefield",
                "city": "Bengaluru",
                "state": "Karnataka",
                "postal_code": "560066",
            },
        )

        student1, _ = Student.objects.get_or_create(
            admission_number="AIA-2026-0001",
            defaults={
                "user": role_users[UserRole.STUDENT],
                "parent": parent1,
                "roll_number": "10A-01",
                "session": session,
                "current_class": grade_10,
                "section": sec_10a,
                "date_of_birth": date(2011, 5, 14),
                "gender": "MALE",
                "blood_group": "O+",
                "address": "42 Emerald Heights, Whitefield, Bengaluru",
                "admission_date": date(2022, 4, 5),
                "status": Student.Status.ACTIVE,
            },
        )

        # Additional sample students
        extra_students = [
            ("student2@aureliaacademy.edu", "Diya", "Reddy", "AIA-2026-0002", "10A-02", "FEMALE"),
            ("student3@aureliaacademy.edu", "Kabir", "Malhotra", "AIA-2026-0003", "10A-03", "MALE"),
            ("student4@aureliaacademy.edu", "Zoya", "Khan", "AIA-2026-0004", "10A-04", "FEMALE"),
        ]
        all_students = [student1]
        for em, fn, ln, adm_no, rno, gnd in extra_students:
            su, created = User.objects.get_or_create(
                email=em,
                defaults={"username": adm_no.lower(), "first_name": fn, "last_name": ln, "role": UserRole.STUDENT, "is_active": True, "is_email_verified": True},
            )
            if created:
                su.set_password(demo_password)
                su.save()
            st, _ = Student.objects.get_or_create(
                admission_number=adm_no,
                defaults={
                    "user": su,
                    "parent": parent1,
                    "roll_number": rno,
                    "session": session,
                    "current_class": grade_10,
                    "section": sec_10a,
                    "date_of_birth": date(2011, 8, 20),
                    "gender": gnd,
                    "address": "Bengaluru",
                    "admission_date": date(2023, 4, 1),
                },
            )
            all_students.append(st)

        # 5. Admissions
        AdmissionApplication.objects.get_or_create(
            parent_email="prospect.parent@example.com",
            student_first_name="Ishaan",
            defaults={
                "session": session,
                "applying_for_class": grade_10,
                "student_last_name": "Gupta",
                "date_of_birth": date(2011, 9, 12),
                "gender": "MALE",
                "previous_school": "Horizon Public School",
                "parent_name": "Manish Gupta",
                "parent_phone": "+91 9988776655",
                "address": "Indiranagar, Bengaluru",
                "status": AdmissionApplication.Status.SUBMITTED,
            },
        )

        # 6. Attendance, Timetable, Homework, Syllabus, Calendar
        today = timezone.localdate()
        for st in all_students:
            StudentAttendance.objects.get_or_create(
                student=st,
                date=today,
                defaults={"section": sec_10a, "status": AttendanceStatus.PRESENT, "marked_by": role_users[UserRole.TEACHER]},
            )
        StaffAttendance.objects.get_or_create(
            user=role_users[UserRole.TEACHER],
            date=today,
            defaults={"status": AttendanceStatus.PRESENT, "check_in_time": time(8, 15)},
        )

        slot1, _ = TimeSlot.objects.get_or_create(order=1, defaults={"name": "Period 1", "start_time": time(8, 30), "end_time": time(9, 20)})
        slot2, _ = TimeSlot.objects.get_or_create(order=2, defaults={"name": "Period 2", "start_time": time(9, 25), "end_time": time(10, 15)})
        TimetableEntry.objects.get_or_create(
            session=session, section=sec_10a, day_of_week=1, time_slot=slot1,
            defaults={"subject": subjects[0], "teacher": t1, "room_number": "B-201"},
        )
        TimetableEntry.objects.get_or_create(
            session=session, section=sec_10a, day_of_week=1, time_slot=slot2,
            defaults={"subject": subjects[3], "teacher": t2, "room_number": "AI Lab 1"},
        )

        Homework.objects.get_or_create(
            section=sec_10a, subject=subjects[0], title="Quadratic Equations Practice Set",
            defaults={"teacher": t1, "description": "Complete exercises 4.2 Q1-Q10 in your notebook.", "due_date": today + timedelta(days=3)},
        )
        Assignment.objects.get_or_create(
            section=sec_10a, subject=subjects[3], title="Python Data Structures Mini-Project",
            defaults={"teacher": t2, "instructions": "Build a CLI library catalog using dictionaries.", "due_date": timezone.now() + timedelta(days=7)},
        )
        Syllabus.objects.get_or_create(
            session=session, school_class=grade_10, subject=subjects[0],
            defaults={"title": "CBSE/IB Grade 10 Mathematics Syllabus", "content": "Algebra, Trigonometry, Coordinate Geometry, Statistics & Probability."},
        )
        LessonPlan.objects.get_or_create(
            session=session, section=sec_10a, subject=subjects[0], topic="Introduction to Trigonometry",
            defaults={"teacher": t1, "objectives": "Understand sine, cosine, and tangent ratios.", "planned_date": today + timedelta(days=2)},
        )
        AcademicCalendarEvent.objects.get_or_create(
            session=session, title="Annual STEM & Robotics Expo",
            defaults={"event_type": AcademicCalendarEvent.EventType.EVENT, "start_date": today + timedelta(days=14), "end_date": today + timedelta(days=15)},
        )

        # 7. Grade Scale & Examinations
        grades = [
            ("A+", 90, 100, "10.0", "Outstanding"),
            ("A", 80, 89.99, "9.0", "Excellent"),
            ("B+", 70, 79.99, "8.0", "Very Good"),
            ("B", 60, 69.99, "7.0", "Good"),
            ("C", 45, 59.99, "6.0", "Satisfactory"),
            ("D", 33, 44.99, "5.0", "Pass"),
            ("F", 0, 32.99, "0.0", "Needs Improvement"),
        ]
        for g, mn, mx, gp, rem in grades:
            GradeScale.objects.get_or_create(
                grade=g,
                defaults={"min_percentage": Decimal(str(mn)), "max_percentage": Decimal(str(mx)), "grade_point": Decimal(gp), "remarks": rem},
            )

        exam, _ = Exam.objects.get_or_create(
            session=session, name="Mid-Term Examination 2026",
            defaults={"exam_type": Exam.ExamType.MID_TERM, "start_date": today - timedelta(days=20), "end_date": today - timedelta(days=10), "is_published": True},
        )
        sched, _ = ExamSchedule.objects.get_or_create(
            exam=exam, school_class=grade_10, subject=subjects[0],
            defaults={"exam_date": today - timedelta(days=18), "start_time": time(9, 0), "end_time": time(12, 0), "room_number": "Hall A"},
        )
        ExamMark.objects.get_or_create(
            schedule=sched, student=student1,
            defaults={"theory_marks": Decimal("64.00"), "practical_marks": Decimal("18.00"), "internal_marks": Decimal("9.00")},
        )
        ExamResult.objects.get_or_create(
            exam=exam, student=student1,
            defaults={"total_marks_obtained": Decimal("91.00"), "total_max_marks": Decimal("100.00"), "percentage": Decimal("91.00"), "grade": "A+", "rank": 1, "is_passed": True},
        )

        # 8. Advanced Fee Heads, Structures, Installments, Ledgers & Payments
        fee_heads_spec = [
            ("Admission Fee", "ADM", FeeHead.HeadType.ADMISSION),
            ("Registration Fee", "REG", FeeHead.HeadType.REGISTRATION),
            ("Tuition Fee", "TUI", FeeHead.HeadType.TUITION),
            ("Annual Charges", "ANN", FeeHead.HeadType.ANNUAL),
            ("Development Fee", "DEV", FeeHead.HeadType.DEVELOPMENT),
            ("Examination Fee", "EXM", FeeHead.HeadType.EXAMINATION),
            ("Computer Fee", "CMP", FeeHead.HeadType.COMPUTER),
            ("Laboratory Fee", "LAB", FeeHead.HeadType.LABORATORY),
            ("Library Fee", "LIB", FeeHead.HeadType.LIBRARY),
            ("Sports Fee", "SPT", FeeHead.HeadType.SPORTS),
            ("Transport Fee", "TRN", FeeHead.HeadType.TRANSPORT),
            ("Hostel Fee", "HST", FeeHead.HeadType.HOSTEL),
            ("Smart Class Fee", "SMC", FeeHead.HeadType.SMART_CLASS),
            ("Activity Fee", "ACT", FeeHead.HeadType.ACTIVITY),
            ("Miscellaneous Fee", "MSC", FeeHead.HeadType.MISCELLANEOUS),
        ]
        heads_map = {}
        for h_name, h_code, h_type in fee_heads_spec:
            fh, _ = FeeHead.objects.get_or_create(code=h_code, defaults={"name": h_name, "head_type": h_type})
            heads_map[h_code] = fh

        day_group, _ = FeeGroup.objects.get_or_create(code="DAY", defaults={"name": "Day Scholar"})
        late_rule, _ = LateFeeRule.objects.get_or_create(
            name="Standard Daily Late Fee",
            defaults={"rule_type": LateFeeRule.RuleType.DAILY, "amount": Decimal("50.00"), "grace_period_days": 5, "max_late_fee": Decimal("1000.00")},
        )

        cat_tuition, _ = FeeCategory.objects.get_or_create(name="Tuition Fee", defaults={"category_type": FeeCategory.CategoryType.TUITION})
        fs, _ = FeeStructure.objects.get_or_create(
            session=session, school_class=grade_10, category=cat_tuition, frequency="QUARTERLY",
            defaults={
                "name": "Class 10 Standard Quarterly Plan",
                "fee_group": day_group,
                "late_fee_rule": late_rule,
                "amount": Decimal("98000.00"),
                "late_fee_per_day": Decimal("50.00"),
                "applicable_from": date(2026, 4, 1),
                "applicable_to": date(2027, 3, 31),
                "status": FeeStructure.Status.ACTIVE,
                "is_published": True,
            },
        )
        for code, amt in [("TUI", "72000.00"), ("CMP", "8000.00"), ("LAB", "6000.00"), ("ANN", "12000.00")]:
            FeeStructureItem.objects.get_or_create(fee_structure=fs, fee_head=heads_map[code], defaults={"amount": Decimal(amt)})
        fs.recalculate_total()
        if not fs.installments.exists():
            generate_installments_for_structure(fs, base_date=date(2026, 4, 10))

        ledger1 = allocate_fee_structure_to_student(student1, fs, user=role_users[UserRole.ACCOUNTANT])
        if not ledger1.payments.exists():
            first_charge = ledger1.charges.first()
            fp = FeePayment.objects.create(
                student=student1,
                ledger=ledger1,
                charge=first_charge,
                amount=first_charge.amount if first_charge else Decimal("24500.00"),
                payment_method=FeePayment.Method.RAZORPAY,
                gateway_order_id="order_demo_seed_001",
                gateway_payment_id="pay_demo_seed_001",
            )
            confirm_fee_payment(fp.pk, collected_by=role_users[UserRole.ACCOUNTANT])

        disc_s1, d_created = StudentDiscount.objects.get_or_create(
            student=student1, session=session, category=StudentDiscount.Category.MERIT,
            defaults={"discount_type": "PERCENT", "value": Decimal("10.00"), "reason": "Top rank in Grade 9"},
        )
        if d_created:
            approve_student_discount(disc_s1, role_users[UserRole.PRINCIPAL])

        FeeDiscount.objects.get_or_create(name="Academic Merit Scholarship", defaults={"discount_type": "PERCENT", "value": Decimal("15.00"), "is_scholarship": True})

        inv_paid, _ = StudentFee.objects.get_or_create(
            student=student1, fee_structure=fs, installment_label="Quarter 1 (Apr-Jun)",
            defaults={"due_date": date(2026, 4, 10), "base_amount": Decimal("24500.00"), "paid_amount": Decimal("24500.00"), "status": StudentFee.Status.PAID},
        )
        StudentFee.objects.get_or_create(
            student=student1, fee_structure=fs, installment_label="Quarter 2 (Jul-Sep)",
            defaults={"due_date": today + timedelta(days=10), "base_amount": Decimal("24500.00"), "paid_amount": Decimal("0.00"), "status": StudentFee.Status.PENDING},
        )
        PaymentTransaction.objects.get_or_create(
            student_fee=inv_paid,
            defaults={"amount": Decimal("24500.00"), "payment_method": PaymentTransaction.Method.RAZORPAY, "status": PaymentTransaction.Status.SUCCESS, "paid_at": timezone.now(), "razorpay_payment_id": "pay_demo_998877"},
        )

        # 9. Library, Transport, Payroll, Inventory
        bcat, _ = BookCategory.objects.get_or_create(name="Science & Computing")
        book, _ = Book.objects.get_or_create(
            isbn="978-0134685991",
            defaults={"category": bcat, "title": "Effective Python & Algorithms", "author": "Brett Slatkin", "publisher": "Addison-Wesley", "total_copies": 10, "available_copies": 9},
        )
        BookIssue.objects.get_or_create(
            book=book, borrower=role_users[UserRole.STUDENT], status=BookIssue.Status.ISSUED,
            defaults={"due_date": today + timedelta(days=14), "issued_by": role_users[UserRole.LIBRARIAN]},
        )

        veh, _ = Vehicle.objects.get_or_create(
            registration_number="KA-01-AB-4455",
            defaults={"vehicle_model": "Tata Starbus Ultra AC", "capacity": 42, "driver_name": "Ramesh Kumar", "driver_phone": "+91 9845012345", "driver_license": "DL-KA-2015-9981"},
        )
        route, _ = Route.objects.get_or_create(
            name="Route 01 - Whitefield Express",
            defaults={"vehicle": veh, "start_point": "ITPL Main Gate", "end_point": "Aurelia Campus", "monthly_fee": Decimal("3200.00")},
        )
        stop, _ = BusStop.objects.get_or_create(
            route=route, name="Emerald Heights Gate",
            defaults={"pickup_time": time(7, 25), "drop_time": time(15, 50), "order": 1},
        )
        TransportAllocation.objects.get_or_create(student=student1, defaults={"route": route, "bus_stop": stop})

        sal, _ = SalaryStructure.objects.get_or_create(
            user=role_users[UserRole.TEACHER],
            defaults={"basic_salary": Decimal("55000.00"), "hra_allowance": Decimal("16500.00"), "transport_allowance": Decimal("3500.00"), "pf_deduction": Decimal("3600.00"), "tax_deduction": Decimal("4200.00")},
        )
        PayrollRecord.objects.get_or_create(
            user=role_users[UserRole.TEACHER], month=today.month, year=today.year,
            defaults={"gross_salary": sal.gross_salary, "total_deductions": sal.total_deductions, "net_salary": sal.net_salary, "status": PayrollRecord.Status.PAID, "paid_on": today},
        )

        vendor, _ = Vendor.objects.get_or_create(name="EduTech Supplies India", defaults={"phone": "+91 80 22334455", "email": "sales@edutech.in"})
        icat, _ = InventoryCategory.objects.get_or_create(name="Smart Classroom Hardware")
        item, _ = InventoryItem.objects.get_or_create(
            sku="INV-PROJ-01",
            defaults={"category": icat, "name": "4K Interactive Smart Board", "item_type": "ASSET", "quantity_in_stock": 18, "reorder_level": 5, "unit_price": Decimal("85000.00")},
        )
        PurchaseRecord.objects.get_or_create(
            vendor=vendor, item=item, invoice_number="PO-2026-001",
            defaults={"quantity": 5, "total_cost": Decimal("425000.00"), "purchase_date": today - timedelta(days=30)},
        )

        # 10. Notifications & Announcements
        Announcement.objects.get_or_create(
            title="Mid-Term Results Published",
            defaults={"message": "Mid-Term 2026 report cards are now live on the Student & Parent portals.", "target_role": "ALL", "is_pinned": True, "published_by": role_users[UserRole.PRINCIPAL]},
        )
        Circular.objects.get_or_create(
            reference_number="CIR-2026-014",
            defaults={"title": "Annual Science & AI Symposium Schedule", "content": "Parents are cordially invited to attend the Annual STEM Expo.", "audience": "All Parents & Students"},
        )
        Notification.objects.get_or_create(
            recipient=role_users[UserRole.PARENT],
            title="Quarter 2 Fee Reminder",
            defaults={"message": "Quarter 2 tuition fee invoice is due shortly. Pay securely online via Razorpay.", "link_url": "/erp/fees/"},
        )

        # 11. Website CMS
        SchoolSiteSettings.get_solo()
        Banner.objects.get_or_create(title="Admissions Open 2026-27", defaults={"subtitle": "Join a vibrant K-12 learning community.", "cta_label": "Apply Online", "cta_url": "/admissions/apply/", "order": 1})

        cms_pages = [
            ("about-us", "About Our School", "Discover the heritage, philosophy, and global standards of Aurelia International Academy.", "Founded in 1998, Aurelia International Academy delivers holistic K-12 education combining academic rigor with innovation, sports, and ethical leadership."),
            ("management", "School Management", "Visionary leadership guiding institutional excellence.", "Our Board of Governors comprises distinguished educators, technologists, and philanthropists dedicated to student success."),
            ("vision-mission", "Vision & Mission", "Our guiding compass for future-ready education.", "Vision: To nurture compassionate global citizens. Mission: To foster inquiry, creativity, and resilience through personalized mentorship."),
            ("academics", "Academic Programs", "K-12 pathways designed for intellectual depth.", "From Early Years Montessori-inspired discovery to Senior Secondary STEM, Commerce, and Humanities."),
            ("curriculum", "Curriculum Framework", "Balanced IB & CBSE aligned pedagogy.", "Our curriculum integrates experiential labs, coding & AI literacy, languages, and performing arts."),
            ("facilities", "Campus Facilities", "World-class infrastructure built for discovery.", "28-acre green campus featuring AI & Robotics Labs, Olympic Swimming Pool, Performing Arts Center, and Digital Library."),
            ("infrastructure", "Smart Infrastructure", "Safe, sustainable, technology-enabled learning spaces.", "Solar-powered classrooms, 24/7 CCTV, GPS-tracked AC buses, and high-speed campus Wi-Fi."),
            ("school-policies", "School Policies", "Transparent governance for safety and wellbeing.", "Includes Anti-Bullying Policy, Child Safeguarding Policy, Academic Integrity Code, and Digital Citizenship."),
            ("mandatory-disclosures", "Mandatory Disclosures", "Public compliance & affiliation records.", "Affiliation No: 8309921 | School Code: 45120 | Fire Safety, Building Safety, and Trust Registration documents available."),
        ]
        for slug, title, sub, content in cms_pages:
            WebsitePage.objects.get_or_create(slug=slug, defaults={"title": title, "subtitle": sub, "content": content})

        events_data = [
            ("Annual STEM & Robotics Olympiad", today + timedelta(days=12), "Main Innovation Hub"),
            ("Inter-House Athletic Championship", today + timedelta(days=25), "Olympic Track & Field"),
            ("Parent-Teacher Academic Summit", today + timedelta(days=34), "Grand Auditorium"),
        ]
        for title, dt, loc in events_data:
            SchoolEvent.objects.get_or_create(title=title, defaults={"event_date": dt, "location": loc, "description": f"Join us for {title} at {loc}."})

        news_data = [
            ("aurelia-wins-national-robotics", "Aurelia Robotics Team Wins National Championship", "Grade 10 students secure 1st place at the National AI & Robotics Challenge."),
            ("new-quantum-stem-wing", "Inauguration of the New AI & Quantum STEM Wing", "State-of-the-art maker space with 3D printers and GPU workstations."),
            ("100-percent-board-distinction", "100% Distinction in Senior Secondary Board Exams", "Aurelia scholars achieve record university placements worldwide."),
        ]
        for slug, title, summary in news_data:
            NewsArticle.objects.get_or_create(slug=slug, defaults={"title": title, "summary": summary, "content": f"{summary} Full coverage from Aurelia Campus Press."})

        testimonials_data = [
            ("Dr. Kavita Rao", "Parent, Grade 10", "The faculty mentorship and digital transparency through the ERP portal have transformed our daughter's learning journey."),
            ("Arjun Deshmukh", "Parent, Grade 6", "From robotics labs to classical music, Aurelia balances academics and creativity effortlessly."),
            ("Elena Rostova", "Alumna, Class of 2024", "Aurelia gave me the confidence and research foundation to earn a full scholarship at ETH Zurich."),
        ]
        for author, role, quote in testimonials_data:
            Testimonial.objects.get_or_create(author_name=author, defaults={"author_role": role, "quote": quote})

        achievements_data = [
            ("National Green Campus Award 2026", "2026", "Sustainability", "Recognized for 100% solar energy adoption and zero-waste campus."),
            ("Best STEM Curriculum Innovation", "2026", "Academics", "Awarded by the International Education Council."),
        ]
        for title, yr, cat, desc in achievements_data:
            Achievement.objects.get_or_create(title=title, defaults={"year": yr, "category": cat, "description": desc})

        gallery_data = [
            ("AI & Robotics Innovation Lab", "Academics"),
            ("Olympic Aquatic Complex", "Sports"),
            ("Grand Symphony Auditorium", "Arts"),
            ("Solar-Powered Smart Classrooms", "Campus"),
        ]
        for title, cat in gallery_data:
            GalleryItem.objects.get_or_create(title=title, defaults={"category": cat, "caption": f"{title} at Aurelia Campus"})

        self.stdout.write(self.style.SUCCESS("Seeded School ERP & CMS successfully! Demo password for all accounts: SchoolERP@2026!"))
