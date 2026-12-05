from re import compile
from playwright.sync_api import Page, expect
from django.conf import settings


def test_search_equipment_by_name(page: Page) -> None:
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

    # choose an agency
    agency_select = page.locator("#id_agence")
    agency_select.select_option(label="UI Test - Paris (Paris)")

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
        "UI Test - Paris" in name for name in visible_customer_names
    ), f"Customers from another agency are visible: {visible_customer_names}"
    assert any("Alice Exemple" in name for name in visible_customer_names)
    assert any("Bob Exemple" in name for name in visible_customer_names)
    assert not any("Chloe Exemple" in name for name in visible_customer_names)
