from decimal import Decimal
from django.db import transaction
from .models import Exam, ExamMark, ExamResult, GradeScale


def resolve_grade(percentage: Decimal) -> str:
    scale = GradeScale.objects.filter(min_percentage__lte=percentage, max_percentage__gte=percentage).first()
    if scale:
        return scale.grade
    return "F" if percentage < Decimal("33.00") else "C"


@transaction.atomic
def compute_exam_results(exam: Exam):
    """Calculate totals, percentages, grades, pass/fail, and ranks for all students in an exam."""
    marks = ExamMark.objects.filter(schedule__exam=exam).select_related("schedule", "student")
    by_student: dict[int, dict] = {}

    for m in marks:
        entry = by_student.setdefault(
            m.student_id,
            {"student": m.student, "obtained": Decimal("0.00"), "max_total": Decimal("0.00"), "passed": True},
        )
        entry["obtained"] += m.total_obtained
        entry["max_total"] += m.schedule.max_total_marks
        if not m.is_passed:
            entry["passed"] = False

    results = []
    for data in by_student.values():
        max_m = data["max_total"] or Decimal("1.00")
        pct = (data["obtained"] / max_m * Decimal("100.00")).quantize(Decimal("0.01"))
        grade = resolve_grade(pct)
        res, _ = ExamResult.objects.update_or_create(
            exam=exam,
            student=data["student"],
            defaults={
                "total_marks_obtained": data["obtained"],
                "total_max_marks": data["max_total"],
                "percentage": pct,
                "grade": grade,
                "is_passed": data["passed"],
            },
        )
        results.append(res)

    # Assign ranks sorted by percentage descending
    results.sort(key=lambda r: r.percentage, reverse=True)
    for idx, res in enumerate(results, start=1):
        res.rank = idx
        res.save(update_fields=["rank"])
    return len(results)
