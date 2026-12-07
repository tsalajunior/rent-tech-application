from re import compile

from django.conf import settings
from playwright.sync_api import Dialog, Page, expect


def test_return_rental(page: Page) -> None:
    page.goto('/login/')

    page.get_by_label("Nom d'utilisateur").fill("ui_employee_a")
    page.get_by_label("Mot de passe").fill(settings.UI_TEST_PASSWORD)
    page.get_by_role("button", name="Se connecter").click()
    
    expect(page).to_have_url(compile(r"^http://[^/]+/$"))
    expect(page.get_by_role("heading", name="Tableau de bord", exact=True)).to_be_visible()
    expect(page.get_by_role("link", name="ui_employee_a", exact=True)).to_be_visible()
    expect(page.get_by_text(" Agence de Paris (UI Test - Paris) ", exact=True)).to_be_visible()

    page.get_by_role("button", name="Menu").or_(page.locator("summary", has_text="Menu")).click()

    rentals_link = page.get_by_role("link", name="Locations", exact=True)
    expect(rentals_link).to_be_visible()
    rentals_link.click()

    expect(page).to_have_url(compile(r"^https?://[^/]+/locations/$"))
    expect(page.get_by_role("heading", name="Locations de comptoir", exact=True)).to_be_visible()

    rentals_table = page.locator('table tbody')
    expect(rentals_table).to_be_visible()

    active_rental_row = rentals_table.locator('tr', has_text='En cours').first
    expect(active_rental_row).to_be_visible()
    rental_identifier = active_rental_row.locator("td").first.inner_text().strip()

    actions_button = active_rental_row.get_by_role("button")
    expect(actions_button).to_be_visible()
    actions_button.click()

    actions_menu = active_rental_row.locator(".action-dropdown")
    return_link = actions_menu.get_by_role(
        "button", name="Clôturer / Retour", exact=True
    )
    expect(return_link).to_be_visible()

    captured_messages: list[str] = []

    def accept_return_dialog(dialog: Dialog) -> None:
        assert dialog.type == "confirm"
        captured_messages.append(dialog.message)
        dialog.accept()

    page.once("dialog", accept_return_dialog)
    return_link.click()

    assert len(captured_messages) == 1
    assert captured_messages[0].startswith("Confirmer le retour ?")

    expect(page).to_have_url(compile(r"^https?://[^/]+/locations/$"))

    returned_rental_row = rentals_table.locator(
        "tr", has_text=rental_identifier
    )
    expect(returned_rental_row.get_by_text("Terminée", exact=True)).to_be_visible()

    returned_rental_row.get_by_role("button", name="Actions").click()
    returned_actions_menu = returned_rental_row.locator(".action-dropdown")
    expect(returned_actions_menu).to_be_visible()
    expect(
        returned_actions_menu.get_by_role(
            "button", name="Clôturer / Retour", exact=True
        )
    ).to_have_count(0)
    