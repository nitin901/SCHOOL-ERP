from django.urls import path
from . import views

app_name = "website_cms"

urlpatterns = [
    path("", views.home_view, name="home"),
    path("about/", views.about_view, name="about"),
    path("management/", views.management_view, name="management"),
    path("principal-message/", views.principal_message_view, name="principal_message"),
    path("vision-mission/", views.vision_mission_view, name="vision_mission"),
    path("academics/", views.academics_view, name="academics"),
    path("curriculum/", views.curriculum_view, name="curriculum"),
    path("classes/", views.classes_view, name="classes"),
    path("faculty/", views.faculty_view, name="faculty"),
    path("infrastructure/", views.infrastructure_view, name="infrastructure"),
    path("facilities/", views.facilities_view, name="facilities"),
    path("admissions/", views.admissions_view, name="admissions"),
    path("admissions/apply/", views.online_admission_view, name="online_admission"),
    path("fee-structure/", views.fee_structure_view, name="fee_structure"),
    path("gallery/", views.gallery_view, name="gallery"),
    path("events/", views.events_view, name="events"),
    path("achievements/", views.achievements_view, name="achievements"),
    path("news/", views.news_view, name="news"),
    path("news/<slug:slug>/", views.news_detail_view, name="news_detail"),
    path("contact/", views.contact_view, name="contact"),
    path("policies/", views.policies_view, name="policies"),
    path("disclosures/", views.disclosures_view, name="disclosures"),
    path("page/<slug:slug>/", views.dynamic_page_view, name="dynamic_page"),
]
