from django.urls import path

from . import views

app_name = "events"

urlpatterns = [
    path("", views.feed, name="feed"),
    path("e/<slug:slug>/", views.detail, name="detail"),
    path("e/<slug:slug>/calendar.ics", views.event_ics, name="ics"),
    path("c/", views.cities, name="cities"),
    path("c/<slug:city_slug>/", views.feed, name="city"),
    path("submit/", views.submit, name="submit"),
    path("submit/thanks/", views.submit_thanks, name="submit_thanks"),
    path("api/events/", views.api_events, name="api_events"),
]
