from datetime import timedelta
from re import compile

from playwright.sync_api import Page, expect
from django.conf import settings
from django.utils import timezone


def test_remove_equipment(page: Page) -> None:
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

    names_value = ["Camera UI Lyon", "Ordinateur portable UI Lyon", "Camescope UI Lyon"]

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

    # dates calculation and filling
    start_date = timezone.localdate() + timedelta(days=1)
    end_date = start_date + timedelta(days=2)
    start_date_input = page.locator("#id_date_debut")
    start_date_input.fill(start_date.isoformat())
    end_date_input = page.locator("#id_retour_prevue")
    end_date_input.fill(end_date.isoformat())

    # remove the second equipment from the list
    equipment_remove_btn = selected_all_equipments.get_by_role(
        "button", name="Retirer"
    ).nth(1)

    equipment_remove_btn.click()

    expect(selected_all_equipments.get_by_text("Ordinateur portable UI Lyon")).not_to_be_visible()

    total_amount = page.locator("#displayMontantTotal")
    caution = page.locator("#displayCaution")
    total_counter = page.locator("#displayTotalComptoir")

    expect(total_counter.get_by_text("150.00 €")).to_be_visible()
    expect(total_amount.get_by_text("100.00 €")).to_be_visible()
    expect(caution.get_by_text("50.00 €")).to_be_visible()

    expect(start_date_input).to_have_value(start_date.isoformat())
    expect(end_date_input).to_have_value(end_date.isoformat())
