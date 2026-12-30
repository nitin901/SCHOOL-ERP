from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from apps.academics.models import SchoolClass, Subject
from apps.fees.models import FeeStructure
from apps.notifications.models import Announcement
from apps.teachers.models import TeacherProfile
from .forms import AdmissionEnquiryForm, ContactMessageForm, OnlineAdmissionForm
from .models import (
    Achievement,
    Banner,
    GalleryItem,
    NewsArticle,
    SchoolEvent,
    SchoolSiteSettings,
    Testimonial,
    WebsitePage,
)


def home_view(request):
    enquiry_form = AdmissionEnquiryForm(request.POST or None)
    if request.method == "POST" and enquiry_form.is_valid():
        enquiry_form.save()
        messages.success(request, "Thank you! Our admissions counselor will contact you shortly.")
        return redirect("website_cms:home")

    context = {
        "site": SchoolSiteSettings.get_solo(),
        "banners": Banner.objects.filter(is_active=True)[:3],
        "faculty": TeacherProfile.objects.select_related("user", "department").filter(show_on_website=True)[:6],
        "gallery": GalleryItem.objects.filter(is_featured=True)[:6],
        "events": SchoolEvent.objects.filter(is_published=True)[:4],
        "news": NewsArticle.objects.filter(is_published=True)[:3],
        "announcements": Announcement.objects.all()[:4],
        "testimonials": Testimonial.objects.filter(is_active=True)[:6],
        "classes": SchoolClass.objects.all()[:6],
        "enquiry_form": enquiry_form,
    }
    return render(request, "public/home.html", context)


def _render_cms_page(request, slug: str, fallback_title: str = "Information"):
    page = WebsitePage.objects.filter(slug=slug, is_published=True).first()
    if not page:
        page = WebsitePage(slug=slug, title=fallback_title, subtitle="Aurelia International Academy", content="Content editable from ERP CMS.")
    return render(request, "public/cms_page.html", {"page": page})


def about_view(request):
    return _render_cms_page(request, "about-us", "About Us")


def management_view(request):
    return _render_cms_page(request, "management", "School Management")


def principal_message_view(request):
    site = SchoolSiteSettings.get_solo()
    return render(request, "public/principal_message.html", {"site": site})


def vision_mission_view(request):
    site = SchoolSiteSettings.get_solo()
    return render(request, "public/vision_mission.html", {"site": site})


def academics_view(request):
    return _render_cms_page(request, "academics", "Academic Programs")


def curriculum_view(request):
    subjects = Subject.objects.all()[:20]
    page = WebsitePage.objects.filter(slug="curriculum", is_published=True).first()
    return render(request, "public/curriculum.html", {"page": page, "subjects": subjects})


def classes_view(request):
    classes = SchoolClass.objects.prefetch_related("sections", "subjects").all()
    return render(request, "public/classes.html", {"classes": classes})


def faculty_view(request):
    faculty = TeacherProfile.objects.select_related("user", "department").filter(show_on_website=True)
    return render(request, "public/faculty.html", {"faculty": faculty})


def infrastructure_view(request):
    return _render_cms_page(request, "infrastructure", "Infrastructure")


def facilities_view(request):
    return _render_cms_page(request, "facilities", "School Facilities")


def admissions_view(request):
    site = SchoolSiteSettings.get_solo()
    return render(request, "public/admissions.html", {"site": site})


def online_admission_view(request):
    form = OnlineAdmissionForm(request.POST or None, request.FILES or None)
    submitted_app = None
    if request.method == "POST" and form.is_valid():
        submitted_app = form.save()
        messages.success(
            request,
            f"Application submitted! Your reference number is {submitted_app.application_number}.",
        )
        form = OnlineAdmissionForm()
    return render(request, "public/online_admission.html", {"form": form, "submitted_app": submitted_app})


def fee_structure_view(request):
    structures = FeeStructure.objects.select_related("session", "school_class", "category").order_by("school_class__numeric_order")
    return render(request, "public/fee_structure.html", {"structures": structures})


def gallery_view(request):
    category = request.GET.get("category", "")
    items = GalleryItem.objects.all()
    if category:
        items = items.filter(category__iexact=category)
    categories = GalleryItem.objects.values_list("category", flat=True).distinct()
    return render(request, "public/gallery.html", {"items": items, "categories": categories, "active_category": category})


def events_view(request):
    events = SchoolEvent.objects.filter(is_published=True)
    return render(request, "public/events.html", {"events": events})


def achievements_view(request):
    achievements = Achievement.objects.all()
    return render(request, "public/achievements.html", {"achievements": achievements})


def news_view(request):
    articles = NewsArticle.objects.filter(is_published=True)
    return render(request, "public/news.html", {"articles": articles})


def news_detail_view(request, slug):
    article = get_object_or_404(NewsArticle, slug=slug, is_published=True)
    return render(request, "public/news_detail.html", {"article": article})


def contact_view(request):
    form = ContactMessageForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Your message has been sent. We will respond within 24 hours.")
        return redirect("website_cms:contact")
    return render(request, "public/contact.html", {"form": form})


def policies_view(request):
    return _render_cms_page(request, "school-policies", "School Policies")


def disclosures_view(request):
    return _render_cms_page(request, "mandatory-disclosures", "Mandatory Disclosures")


def dynamic_page_view(request, slug):
    page = get_object_or_404(WebsitePage, slug=slug, is_published=True)
    return render(request, "public/cms_page.html", {"page": page})
