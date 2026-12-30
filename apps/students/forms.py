from django import forms
from apps.academics.models import AcademicSession, SchoolClass, Section
from .models import Student


class StudentCreateForm(forms.Form):
    first_name = forms.CharField(max_length=100, widget=forms.TextInput(attrs={"class": "form-control"}))
    last_name = forms.CharField(max_length=100, widget=forms.TextInput(attrs={"class": "form-control"}))
    email = forms.EmailField(widget=forms.EmailInput(attrs={"class": "form-control"}))
    admission_number = forms.CharField(max_length=32, widget=forms.TextInput(attrs={"class": "form-control"}))
    roll_number = forms.CharField(max_length=20, required=False, widget=forms.TextInput(attrs={"class": "form-control"}))
    session = forms.ModelChoiceField(queryset=AcademicSession.objects.all(), widget=forms.Select(attrs={"class": "form-select"}))
    current_class = forms.ModelChoiceField(queryset=SchoolClass.objects.all(), widget=forms.Select(attrs={"class": "form-select"}))
    section = forms.ModelChoiceField(queryset=Section.objects.all(), widget=forms.Select(attrs={"class": "form-select"}))
    date_of_birth = forms.DateField(widget=forms.DateInput(attrs={"type": "date", "class": "form-control"}))
    gender = forms.ChoiceField(choices=[("MALE", "Male"), ("FEMALE", "Female"), ("OTHER", "Other")], widget=forms.Select(attrs={"class": "form-select"}))
    admission_date = forms.DateField(widget=forms.DateInput(attrs={"type": "date", "class": "form-control"}))
    address = forms.CharField(widget=forms.Textarea(attrs={"class": "form-control", "rows": 2}))


class StudentUpdateForm(forms.ModelForm):
    class Meta:
        model = Student
        fields = ["roll_number", "current_class", "section", "blood_group", "address", "status", "photo"]
