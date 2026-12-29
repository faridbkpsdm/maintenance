from django.urls import path, re_path
from . import views

app_name = 'pages'

urlpatterns = [
    path('favicon.ico', views.favicon_view, name='favicon'),
    path('__hub__/', views.hub_view, name='hub'),
    path('__health__/', views.health_check, name='health'),
    path('__preview__/<slug:slug>/', views.preview_site, name='preview'),
    re_path(r'^(?P<extra_path>.*)$', views.maintenance_dispatch, name='dispatch'),
]
