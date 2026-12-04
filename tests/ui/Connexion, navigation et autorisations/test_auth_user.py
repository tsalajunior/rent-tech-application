from re import compile
from django.conf import settings
from playwright.sync_api import Page, expect
import pytest

# @pytest.mark.skip
def test_user_can_sign_in_and_reach_dashboard(page: Page) -> None:
    page.goto("/login/")

    page.get_by_label("Nom d'utilisateur").fill("ui_employee_a")
    page.get_by_label("Mot de passe").fill(settings.UI_TEST_PASSWORD)
    page.get_by_role("button", name="Se connecter").click()

    expect(page).to_have_url(compile(r"^http://[^/]+/$"))
    expect(page.get_by_role("heading", name="Tableau de bord", exact=True)).to_be_visible()
    expect(page.get_by_role("link", name="ui_employee_a", exact=True)).to_be_visible()
    expect(page.get_by_text(" Agence de Paris (UI Test - Paris) ", exact=True)).to_be_visible()

# @pytest.mark.skip
def test_user_can_not_see_reverved_link(page:Page) -> None:
    page.goto("/login/")

    page.get_by_label("Nom d'utilisateur").fill("ui_employee_a")
    page.get_by_label("Mot de passe").fill(settings.UI_TEST_PASSWORD)
    page.get_by_role("button", name="Se connecter").click()

    expect(page).to_have_url(compile(r"^http://[^/]+/$"))
    # dropdown menu
    page.get_by_role("button", name="Menu").or_(page.locator("summary", has_text="Menu")).click()
    
    # check if the "Agences", "Catégories", "Utilisateurs" links are not visible
    for label in ("Agences", "Catégories", "Utilisateurs"):
        expect(page.get_by_role("link", name=label, exact=True)).not_to_be_visible()

    for path in ("/agences/", "/categories/", "/utilisateurs/"):
        page.goto(path)
        expect(page).to_have_url(compile(r"^http://[^/]+/$"))
        expect(page.get_by_role("heading", name="Tableau de bord", exact=True)).to_be_visible()