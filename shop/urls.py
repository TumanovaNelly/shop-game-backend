from django.urls import path

from . import views

urlpatterns = [
    path("config/", views.get_config),
    path("game/", views.create_game),
    path("game/<str:session_key>/", views.get_game),
    path("game/<str:session_key>/manage/", views.apply_manage),
]