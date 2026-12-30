import pytest
from django.core.management import call_command
from django.urls import reverse
from apps.website_cms.models import AdmissionEnquiry, ContactMessage


@pytest.mark.django_db
def test_public_website_pages_load_successfully(client):
    call_command("seed_school_erp")
    url_names = [
        "website_cms:home",
        "website_cms:about",
        "website_cms:management",
        "website_cms:principal_message",
        "website_cms:vision_mission",
        "website_cms:academics",
        "website_cms:curriculum",
        "website_cms:classes",
        "website_cms:faculty",
        "website_cms:infrastructure",
        "website_cms:facilities",
        "website_cms:admissions",
        "website_cms:online_admission",
        "website_cms:fee_structure",
        "website_cms:gallery",
        "website_cms:events",
        "website_cms:achievements",
        "website_cms:news",
        "website_cms:contact",
        "website_cms:policies",
        "website_cms:disclosures",
    ]
    for name in url_names:
        resp = client.get(reverse(name))
        assert resp.status_code == 200, f"Failed on {name}"


@pytest.mark.django_db
def test_public_admission_enquiry_and_contact_submission(client):
    call_command("seed_school_erp")
    resp = client.post(
        reverse("website_cms:home"),
        {
            "student_name": "Aarav Test",
            "parent_name": "Meera Test",
            "email": "meera@example.com",
            "phone": "+91 9876543211",
            "grade_applying": "Grade 5",
            "message": "Interested in campus tour",
        },
    )
    assert resp.status_code == 302
    assert AdmissionEnquiry.objects.filter(email="meera@example.com").exists()

    resp2 = client.post(
        reverse("website_cms:contact"),
        {
            "name": "Visitor",
            "email": "visitor@example.com",
            "subject": "Transport Route",
            "message": "Do buses cover HSR Layout?",
        },
    )
    assert resp2.status_code == 302
    assert ContactMessage.objects.filter(email="visitor@example.com").exists()
