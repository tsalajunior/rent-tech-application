from django.contrib import admin
from django.urls import path, include
from django.contrib.auth import views as auth_views
from django.conf import settings
from django.views.static import serve

urlpatterns = [
    path('admin/', admin.site.urls),
    
    # Route spécifique pour la connexion
    path('login/', auth_views.LoginView.as_view(template_name='core/pages/login.html', redirect_authenticated_user=True), name='login'),
    path('logout/', auth_views.LogoutView.as_view(next_page='login'), name='logout'),
    
    # La racine ( / ) et le reste pointent vers l'application core (protégée par @login_required dans les vues)
    path('', include('core.urls')),
]

if getattr(settings, "UI_TEST_MODE", False):
    urlpatterns.insert(
        0,
        path(
            "static/<path:path>",
            serve,
            {"document_root": settings.BASE_DIR / "core" / "static"},
        ),
    )

handler404 = 'django.views.defaults.page_not_found'