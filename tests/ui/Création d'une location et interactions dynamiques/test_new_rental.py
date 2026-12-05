from re import compile
from playwright.sync_api import Page, expect
from django.conf import settings


def test_create_new_rental(page: Page) -> None:
    page.goto("/login/")

    page.get_by_label("Nom d'utilisateur").fill("ui_admin")
    page.get_by_label("Mot de passe").fill(settings.UI_TEST_PASSWORD)
    page.get_by_role("button", name="Se connecter").click()

    expect(page).to_have_url(compile(r"^http://[^/]+/$"))
    expect(page.get_by_role("heading", name="Tableau de bord", exact=True)).to_be_visible()

    new_rent_btn = page.get_by_role("link", name="+ Nouvelle location", exact=True)
    new_rent_btn.click()

    expect(page).to_have_url('/locations/ajouter/')
    expect(page.get_by_role("heading", name="Enregistrer une nouvelle location", exact=True)).to_be_visible()
