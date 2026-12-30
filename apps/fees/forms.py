from django import forms
from .models import (
    FeeHead,
    FeeStructure,
    FeeStructureItem,
    LateFeeRule,
    Scholarship,
    StudentDiscount,
)


class FeeHeadForm(forms.ModelForm):
    class Meta:
        model = FeeHead
        fields = ["name", "code", "head_type", "is_active", "is_refundable", "description"]
        widgets = {
            "name": forms.TextInput(attrs={"class": "form-control"}),
            "code": forms.TextInput(attrs={"class": "form-control"}),
            "head_type": forms.Select(attrs={"class": "form-select"}),
            "description": forms.Textarea(attrs={"class": "form-control", "rows": 2}),
        }


class FeeStructureForm(forms.ModelForm):
    class Meta:
        model = FeeStructure
        fields = [
            "session", "school_class", "section", "student_category", "fee_group",
            "name", "frequency", "applicable_from", "applicable_to", "late_fee_rule", "status",
        ]
        widgets = {
            "session": forms.Select(attrs={"class": "form-select"}),
            "school_class": forms.Select(attrs={"class": "form-select"}),
            "section": forms.Select(attrs={"class": "form-select"}),
            "student_category": forms.TextInput(attrs={"class": "form-control", "placeholder": "ALL / GENERAL / SIBLING"}),
            "fee_group": forms.Select(attrs={"class": "form-select"}),
            "name": forms.TextInput(attrs={"class": "form-control"}),
            "frequency": forms.Select(attrs={"class": "form-select"}),
            "applicable_from": forms.DateInput(attrs={"type": "date", "class": "form-control"}),
            "applicable_to": forms.DateInput(attrs={"type": "date", "class": "form-control"}),
            "late_fee_rule": forms.Select(attrs={"class": "form-select"}),
            "status": forms.Select(attrs={"class": "form-select"}),
        }


class FeeStructureItemForm(forms.ModelForm):
    class Meta:
        model = FeeStructureItem
        fields = ["fee_head", "amount", "is_optional"]
        widgets = {
            "fee_head": forms.Select(attrs={"class": "form-select"}),
            "amount": forms.NumberInput(attrs={"class": "form-control", "step": "0.01"}),
        }


class LateFeeRuleForm(forms.ModelForm):
    class Meta:
        model = LateFeeRule
        fields = ["name", "rule_type", "amount", "grace_period_days", "max_late_fee", "is_active"]


class StudentDiscountForm(forms.ModelForm):
    class Meta:
        model = StudentDiscount
        fields = ["student", "session", "category", "discount_type", "value", "valid_from", "valid_to", "reason", "supporting_document"]
        widgets = {
            "student": forms.Select(attrs={"class": "form-select"}),
            "session": forms.Select(attrs={"class": "form-select"}),
            "category": forms.Select(attrs={"class": "form-select"}),
            "discount_type": forms.Select(attrs={"class": "form-select"}),
            "value": forms.NumberInput(attrs={"class": "form-control", "step": "0.01"}),
            "valid_from": forms.DateInput(attrs={"type": "date", "class": "form-control"}),
            "valid_to": forms.DateInput(attrs={"type": "date", "class": "form-control"}),
            "reason": forms.Textarea(attrs={"class": "form-control", "rows": 2}),
        }


class ScholarshipForm(forms.ModelForm):
    class Meta:
        model = Scholarship
        fields = ["name", "code", "student", "session", "is_percentage", "value", "criteria"]
        widgets = {
            "name": forms.TextInput(attrs={"class": "form-control"}),
            "code": forms.TextInput(attrs={"class": "form-control"}),
            "student": forms.Select(attrs={"class": "form-select"}),
            "session": forms.Select(attrs={"class": "form-select"}),
            "value": forms.NumberInput(attrs={"class": "form-control", "step": "0.01"}),
            "criteria": forms.Textarea(attrs={"class": "form-control", "rows": 2}),
        }
