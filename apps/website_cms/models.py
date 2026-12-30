from django.db import models
from apps.core.models import TimeStampedModel
from apps.core.validators import validate_image_file


class SchoolSiteSettings(TimeStampedModel):
    """Singleton CMS configuration for the public school website."""

    school_name = models.CharField(max_length=200, default="Aurelia International Academy")
    tagline = models.CharField(max_length=255, default="Inspiring Excellence. Shaping Future Leaders.")
    logo = models.ImageField(upload_to="cms/logo/", blank=True, null=True, validators=[validate_image_file])
    favicon = models.ImageField(upload_to="cms/logo/", blank=True, null=True, validators=[validate_image_file])

    # Hero & Intro
    hero_badge = models.CharField(max_length=100, default="IB & CBSE Accredited • Est. 1998")
    hero_title = models.CharField(max_length=255, default="Where Curiosity Meets World-Class Education")
    hero_subtitle = models.TextField(default="An international-standard campus blending AI-ready STEM labs, holistic arts, and character-first mentorship.")
    hero_cta_text = models.CharField(max_length=60, default="Apply for 2026-27")

    # About, Vision, Mission, Principal
    about_title = models.CharField(max_length=200, default="A Legacy of Academic & Creative Excellence")
    about_content = models.TextField(default="Aurelia International Academy nurtures independent thinkers, ethical leaders, and lifelong learners across K-12.")
    vision_text = models.TextField(default="To empower every learner with intellectual rigor, global empathy, and creative confidence.")
    mission_text = models.TextField(default="Delivering personalized inquiry-driven education supported by modern technology and compassionate educators.")
    principal_name = models.CharField(max_length=120, default="Dr. Eleanor Vance")
    principal_title = models.CharField(max_length=120, default="Principal, Ph.D. Education")
    principal_message = models.TextField(default="Welcome to Aurelia. Every child carries extraordinary potential; our commitment is to provide the environment, mentorship, and spark for that potential to flourish.")
    principal_photo = models.ImageField(upload_to="cms/principal/", blank=True, null=True, validators=[validate_image_file])

    # Contact & SEO
    email = models.EmailField(default="admissions@aureliaacademy.edu")
    phone = models.CharField(max_length=40, default="+91 80 4123 9800")
    address = models.TextField(default="120 Knowledge Park Boulevard, Bengaluru 560066")
    map_embed_url = models.URLField(blank=True)
    admission_status_text = models.CharField(max_length=200, default="Admissions Open for Academic Year 2026-2027")
    meta_title = models.CharField(max_length=160, default="Aurelia International Academy | K-12 School & ERP")
    meta_description = models.TextField(default="Premier K-12 international school with STEM labs, holistic sports, and integrated digital campus.")

    # Interactive Statistics
    stat_students = models.PositiveIntegerField(default=2450)
    stat_faculty = models.PositiveIntegerField(default=185)
    stat_pass_rate = models.CharField(max_length=20, default="99.6%")
    stat_campus_acres = models.CharField(max_length=20, default="28 Acres")

    class Meta:
        verbose_name = "School Site Settings"
        verbose_name_plural = "School Site Settings"

    @classmethod
    def get_solo(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj


class Banner(TimeStampedModel):
    title = models.CharField(max_length=200)
    subtitle = models.CharField(max_length=300, blank=True)
    image = models.ImageField(upload_to="cms/banners/", blank=True, null=True, validators=[validate_image_file])
    cta_label = models.CharField(max_length=60, blank=True)
    cta_url = models.CharField(max_length=255, blank=True)
    is_active = models.BooleanField(default=True)
    order = models.PositiveIntegerField(default=1)

    class Meta:
        ordering = ["order"]


class WebsitePage(TimeStampedModel):
    slug = models.SlugField(max_length=80, unique=True)
    title = models.CharField(max_length=200)
    subtitle = models.CharField(max_length=300, blank=True)
    content = models.TextField()
    meta_description = models.CharField(max_length=255, blank=True)
    is_published = models.BooleanField(default=True)

    class Meta:
        ordering = ["title"]

    def __str__(self):
        return self.title


class GalleryItem(TimeStampedModel):
    class MediaType(models.TextChoices):
        IMAGE = "IMAGE", "Image"
        VIDEO = "VIDEO", "Video"

    title = models.CharField(max_length=150)
    category = models.CharField(max_length=60, default="Campus")
    media_type = models.CharField(max_length=10, choices=MediaType.choices, default=MediaType.IMAGE)
    image = models.ImageField(upload_to="cms/gallery/", blank=True, null=True, validators=[validate_image_file])
    video_url = models.URLField(blank=True)
    caption = models.CharField(max_length=255, blank=True)
    is_featured = models.BooleanField(default=True)

    class Meta:
        ordering = ["-created_at"]


class SchoolEvent(TimeStampedModel):
    title = models.CharField(max_length=200)
    event_date = models.DateField(db_index=True)
    time_label = models.CharField(max_length=80, default="09:00 AM - 02:00 PM")
    location = models.CharField(max_length=150, default="Main Auditorium")
    description = models.TextField()
    is_published = models.BooleanField(default=True)

    class Meta:
        ordering = ["event_date"]


class NewsArticle(TimeStampedModel):
    slug = models.SlugField(max_length=120, unique=True)
    title = models.CharField(max_length=200)
    summary = models.CharField(max_length=300)
    content = models.TextField()
    published_date = models.DateField(auto_now_add=True)
    is_published = models.BooleanField(default=True)

    class Meta:
        ordering = ["-published_date", "-created_at"]


class Testimonial(TimeStampedModel):
    author_name = models.CharField(max_length=120)
    author_role = models.CharField(max_length=120)  # e.g. "Parent, Grade 8"
    quote = models.TextField()
    rating = models.PositiveIntegerField(default=5)
    is_active = models.BooleanField(default=True)


class Achievement(TimeStampedModel):
    title = models.CharField(max_length=200)
    year = models.CharField(max_length=20, default="2026")
    category = models.CharField(max_length=80, default="Academics")
    description = models.TextField()

    class Meta:
        ordering = ["-year", "-created_at"]


class AdmissionEnquiry(TimeStampedModel):
    student_name = models.CharField(max_length=150)
    parent_name = models.CharField(max_length=150)
    email = models.EmailField()
    phone = models.CharField(max_length=20)
    grade_applying = models.CharField(max_length=60)
    message = models.TextField(blank=True)
    is_contacted = models.BooleanField(default=False)

    class Meta:
        ordering = ["-created_at"]
        verbose_name_plural = "Admission Enquiries"


class ContactMessage(TimeStampedModel):
    name = models.CharField(max_length=150)
    email = models.EmailField()
    subject = models.CharField(max_length=200)
    message = models.TextField()
    is_resolved = models.BooleanField(default=False)

    class Meta:
        ordering = ["-created_at"]
