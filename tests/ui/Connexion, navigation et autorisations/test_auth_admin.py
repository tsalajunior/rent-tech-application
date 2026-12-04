from re import compile

from django.conf import settings
from playwright.sync_api import Page, expect


def test_admin_can_sign_in_and_reach_dashboard(page: Page) -> None:
    page.goto("/login/")

    page.get_by_label("Nom d'utilisateur").fill("ui_admin")
    page.get_by_label("Mot de passe").fill(settings.UI_TEST_PASSWORD)
    page.get_by_role("button", name="Se connecter").click()

    expect(page).to_have_url(compile(r"^http://[^/]+/$"))
    expect(page.get_by_role("heading", name="Tableau de bord")).to_be_visible()
    expect(page.get_by_role("link", name="ui_admin", exact=True)).to_be_visible()
    expect(page.get_by_text("Admin", exact=True)).to_be_visible()
