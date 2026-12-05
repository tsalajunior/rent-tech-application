from re import compile
from playwright.sync_api import Page, expect
from django.conf import settings
# import pytest

# @pytest.mark.skip(reason="skipped to check the other test")
def test_search_by_name(page: Page) -> None:
    page.goto("/login/")

    page.get_by_label("Nom d'utilisateur").fill("ui_admin")
    page.get_by_label("Mot de passe").fill(settings.UI_TEST_PASSWORD)
    page.get_by_role("button", name="Se connecter").click()

    expect(page).to_have_url(compile(r"^http://[^/]+/$"))
    expect(
        page.get_by_role("heading", name="Tableau de bord", exact=True)
    ).to_be_visible()

    equipment_btn = page.get_by_role("link", name="+ Nouvelle location", exact=True)
    equipment_btn.click()

    expect(page).to_have_url("/locations/ajouter/")
    expect(page.get_by_role("heading", name="Enregistrer une nouvelle location", exact=True)).to_be_visible()

    # choose an agency
    agency_select = page.locator("#id_agence")
    agency_select.select_option(label="UI Test - Paris (Paris)")
    expect(page.locator("#id_agence")).to_be_visible()
    
    name_value = "Ordinateur portable UI Paris"
    equipment_search_bar = page.locator("#searchEquipement")
    equipment_search_bar.fill(name_value)

    equipment_dropdown = page.locator("#suggestionsList")
    expect(equipment_dropdown).to_be_visible()
    expect(
        equipment_dropdown.get_by_text(
            "Ordinateur portable UI Paris", exact=True
        )
    ).to_be_visible()

def test_search_by_reference(page: Page) -> None:
    page.goto("/login/")

    page.get_by_label("Nom d'utilisateur").fill("ui_admin")
    page.get_by_label("Mot de passe").fill(settings.UI_TEST_PASSWORD)
    page.get_by_role("button", name="Se connecter").click()

    expect(page).to_have_url(compile(r"^http://[^/]+/$"))
    expect(
        page.get_by_role("heading", name="Tableau de bord", exact=True)
    ).to_be_visible()

    equipment_btn = page.get_by_role("link", name="+ Nouvelle location", exact=True)
    equipment_btn.click()

    expect(page).to_have_url("/locations/ajouter/")
    expect(page.get_by_role("heading", name="Enregistrer une nouvelle location", exact=True)).to_be_visible()

    # choose an agency
    agency_select = page.locator("#id_agence")
    agency_select.select_option(label="UI Test - Paris (Paris)")
    expect(page.locator("#id_agence")).to_be_visible()
    
    reference_value = "UI-A-LAPTOP-001"
    equipment_search_bar = page.locator("#searchEquipement")
    equipment_search_bar.fill(reference_value)

    equipment_dropdown = page.locator("#suggestionsList")
    expect(equipment_dropdown).to_be_visible()
    expect(
        equipment_dropdown.get_by_text(
            "UI-A-LAPTOP-001"
        )
    ).to_be_visible()

