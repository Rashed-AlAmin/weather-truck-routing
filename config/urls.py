from django.urls import path

from planner.views import plan_api, routes_api, towns_api

# The React page itself is served at "/" by WhiteNoise (see settings.py).
urlpatterns = [
    path("api/towns/", towns_api, name="towns-api"),
    path("api/routes/", routes_api, name="routes-api"),
    path("api/plan/", plan_api, name="plan-api"),
]
