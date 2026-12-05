from datetime import timedelta
from re import compile

from playwright.sync_api import Page, expect
from django.conf import settings
from django.utils import timezone


def test_dates_amounts(page: Page) -> None:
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

    # check that the agency matches with the customers
    customer_select = page.locator("#id_client")
    customer_options = customer_select.locator("option")
    
    visible_customer_names = []
    
    for option in customer_options.all():
        option_value = option.get_attribute("value")
        option_style = option.get_attribute("style") or ""
        if option_value and "display: none" not in option_style:
            visible_customer_names.append(option.inner_text())
    
    assert visible_customer_names, "No customer options found after selecting an agency"
    assert all(
            "UI Test - Lyon" in name for name in visible_customer_names
    ), f"Customers from another agency are visible: {visible_customer_names}"
    assert not any("Alice Exemple" in name for name in visible_customer_names)
    assert not any("Bob Exemple" in name for name in visible_customer_names)
    assert any("Chloe Exemple" in name for name in visible_customer_names)
    page.locator("#id_client").select_option(label="Chloe Exemple (UI Test - Lyon)")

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

    # dates calculation and filling
    start_date = timezone.localdate() + timedelta(days=1)
    end_date = start_date + timedelta(days=2)
    start_date_input = page.locator("#id_date_debut")
    start_date_input.fill(start_date.isoformat())
    end_date_input = page.locator("#id_retour_prevue")
    end_date_input.fill(end_date.isoformat())

    total_amount = page.locator("#displayMontantTotal")
    caution = page.locator("#displayCaution")
    total_counter = page.locator("#displayTotalComptoir")

    expect(total_counter.get_by_text("240.00 €")).to_be_visible()
    expect(total_amount.get_by_text("160.00 €")).to_be_visible()
    expect(caution.get_by_text("80.00 €")).to_be_visible()

    expect(start_date_input).to_have_value(start_date.isoformat())
    expect(end_date_input).to_have_value(end_date.isoformat())

    validate_btn = page.get_by_role("button", name="Valider la location", exact=True)
    expect(validate_btn).to_be_enabled()
    validate_btn.click()

    expect(page).to_have_url(("/locations/"))
    expect(
        page.get_by_role("heading", name="Locations de comptoir", exact=True)
    ).to_be_visible()

    period_filter = f"Du {start_date.strftime('%d/%m/%Y')} au {end_date.strftime('%d/%m/%Y')}"
    expect(
        page.get_by_role("cell", name=period_filter, exact=True)
    ).to_be_visible()
