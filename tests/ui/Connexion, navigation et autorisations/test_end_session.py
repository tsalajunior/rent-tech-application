from re import compile
from playwright.sync_api import Page, expect
from django.conf import settings


def test_ended_session_redirects_to_login(page:Page) -> None:
    page.goto("/login/")

    page.get_by_label("Nom d'utilisateur").fill("ui_employee_a")
    page.get_by_label("Mot de passe").fill(settings.UI_TEST_PASSWORD)
    page.get_by_role("button", name="Se connecter").click()

    expect(page).to_have_url(compile(r"^http://[^/]+/$"))
    expect(page.get_by_role("heading", name="Tableau de bord", exact=True)).to_be_visible()

    deconnect_button = page.get_by_role("button", name="Déconnexion")
    deconnect_button.click()

    expect(page).to_have_url(compile(r"^http://[^/]+/login/$"))
    expect(page.get_by_role("heading", name="Connexion au comptoir", exact=True)).to_be_visible()
    
    for path in ("/agences/", "/categories/", "/utilisateurs/", "/equipements/"):
        page.goto(path)
        expect(page).to_have_url(compile(r"^http://[^/]+/login/$"))
        expect(page.get_by_role("heading", name="Connexion au comptoir", exact=True)).to_be_visible()
