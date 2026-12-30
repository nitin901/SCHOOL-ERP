from django import forms
from apps.admissions.models import AdmissionApplication
from .models import (
    Achievement,
    AdmissionEnquiry,
    Banner,
    ContactMessage,
    GalleryItem,
    NewsArticle,
    SchoolEvent,
    SchoolSiteSettings,
    Testimonial,
    WebsitePage,
)


class AdmissionEnquiryForm(forms.ModelForm):
    class Meta:
        model = AdmissionEnquiry
        fields = ["student_name", "parent_name", "email", "phone", "grade_applying", "message"]
        widgets = {
            "student_name": forms.TextInput(attrs={"class": "form-control bg-dark text-light border-secondary", "placeholder": "Student Full Name"}),
            "parent_name": forms.TextInput(attrs={"class": "form-control bg-dark text-light border-secondary", "placeholder": "Parent / Guardian Name"}),
            "email": forms.EmailInput(attrs={"class": "form-control bg-dark text-light border-secondary", "placeholder": "Email Address"}),
            "phone": forms.TextInput(attrs={"class": "form-control bg-dark text-light border-secondary", "placeholder": "Phone Number"}),
            "grade_applying": forms.TextInput(attrs={"class": "form-control bg-dark text-light border-secondary", "placeholder": "Grade Applying For (e.g. Grade 5)"}),
            "message": forms.Textarea(attrs={"class": "form-control bg-dark text-light border-secondary", "rows": 3, "placeholder": "Any questions or campus visit preference"}),
        }


class ContactMessageForm(forms.ModelForm):
    class Meta:
        model = ContactMessage
        fields = ["name", "email", "subject", "message"]
        widgets = {
            "name": forms.TextInput(attrs={"class": "form-control bg-dark text-light border-secondary", "placeholder": "Your Name"}),
            "email": forms.EmailInput(attrs={"class": "form-control bg-dark text-light border-secondary", "placeholder": "Your Email"}),
            "subject": forms.TextInput(attrs={"class": "form-control bg-dark text-light border-secondary", "placeholder": "Subject"}),
            "message": forms.Textarea(attrs={"class": "form-control bg-dark text-light border-secondary", "rows": 4, "placeholder": "Your Message"}),
        }


class OnlineAdmissionForm(forms.ModelForm):
    class Meta:
        model = AdmissionApplication
        fields = [
            "session", "applying_for_class", "student_first_name", "student_last_name",
            "date_of_birth", "gender", "previous_school", "parent_name",
            "parent_email", "parent_phone", "address", "student_photo", "birth_certificate",
        ]
        widgets = {
            "session": forms.Select(attrs={"class": "form-select bg-dark text-light border-secondary"}),
            "applying_for_class": forms.Select(attrs={"class": "form-select bg-dark text-light border-secondary"}),
            "student_first_name": forms.TextInput(attrs={"class": "form-control bg-dark text-light border-secondary"}),
            "student_last_name": forms.TextInput(attrs={"class": "form-control bg-dark text-light border-secondary"}),
            "date_of_birth": forms.DateInput(attrs={"type": "date", "class": "form-control bg-dark text-light border-secondary"}),
            "gender": forms.Select(attrs={"class": "form-select bg-dark text-light border-secondary"}),
            "previous_school": forms.TextInput(attrs={"class": "form-control bg-dark text-light border-secondary"}),
            "parent_name": forms.TextInput(attrs={"class": "form-control bg-dark text-light border-secondary"}),
            "parent_email": forms.EmailInput(attrs={"class": "form-control bg-dark text-light border-secondary"}),
            "parent_phone": forms.TextInput(attrs={"class": "form-control bg-dark text-light border-secondary"}),
            "address": forms.Textarea(attrs={"class": "form-control bg-dark text-light border-secondary", "rows": 3}),
            "student_photo": forms.FileInput(attrs={"class": "form-control bg-dark text-light border-secondary"}),
            "birth_certificate": forms.FileInput(attrs={"class": "form-control bg-dark text-light border-secondary"}),
        }


class SchoolSiteSettingsForm(forms.ModelForm):
    class Meta:
        model = SchoolSiteSettings
        exclude = ["created_at", "updated_at"]


class WebsitePageForm(forms.ModelForm):
    class Meta:
        model = WebsitePage
        fields = ["slug", "title", "subtitle", "content", "meta_description", "is_published"]


class NewsArticleForm(forms.ModelForm):
    class Meta:
        model = NewsArticle
        fields = ["slug", "title", "summary", "content", "is_published"]


class SchoolEventForm(forms.ModelForm):
    class Meta:
        model = SchoolEvent
        fields = ["title", "event_date", "time_label", "location", "description", "is_published"]
        widgets = {"event_date": forms.DateInput(attrs={"type": "date"})}


class GalleryItemForm(forms.ModelForm):
    class Meta:
        model = GalleryItem
        fields = ["title", "category", "media_type", "image", "video_url", "caption", "is_featured"]


class TestimonialForm(forms.ModelForm):
    class Meta:
        model = Testimonial
        fields = ["author_name", "author_role", "quote", "rating", "is_active"]


class AchievementForm(forms.ModelForm):
    class Meta:
        model = Achievement
        fields = ["title", "year", "category", "description"]


class BannerForm(forms.ModelForm):
    class Meta:
        model = Banner
        fields = ["title", "subtitle", "image", "cta_label", "cta_url", "is_active", "order"]
