from re import compile
from playwright.sync_api import Page, expect
from django.conf import settings


def test_add_equipment(page: Page) -> None:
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
    expect(
        page.get_by_role(
            "heading", name="Enregistrer une nouvelle location", exact=True
        )
    ).to_be_visible()

    # choose an agency
    agency_select = page.locator("#id_agence")
    agency_select.select_option(label="UI Test - Lyon (Lyon)")
    expect(page.locator("#id_agence")).to_be_visible()

    names_value = ["Ordinateur portable UI Lyon", "Camera UI Lyon", "Camescope UI Lyon"]

    equipment_search_bar = page.locator("#searchEquipement")
    equipment_dropdown = page.locator("#suggestionsList")

    for value in names_value:
        equipment_search_bar.fill(value)
        expect(equipment_dropdown).to_be_visible()

        selected_equipment = equipment_dropdown.get_by_text(value, exact=True)
        expect(selected_equipment).to_be_visible()
        selected_equipment.click()

    selected_all_equipments = page.locator("#selectedEquipmentsContainer")
    for value in names_value:
        expect(selected_all_equipments.get_by_text(value)).to_be_visible()
