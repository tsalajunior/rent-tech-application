from re import compile

from django.conf import settings
from playwright.sync_api import Page, expect


def test_cancel_rental_after_24_hours(page: Page) -> None:
    # Se connecter avec le compte employé de l'agence de Paris.
    page.goto("/login/")
    page.get_by_label("Nom d'utilisateur").fill("ui_employee_a")
    page.get_by_label("Mot de passe").fill(settings.UI_TEST_PASSWORD)
    page.get_by_role("button", name="Se connecter").click()

    expect(page).to_have_url(compile(r"^http://[^/]+/$"))
    expect(page.get_by_role("heading", name="Tableau de bord", exact=True)).to_be_visible()

    # Ouvrir la liste des locations de l'agence.
    page.get_by_role("button", name="Menu").or_(
        page.locator("summary", has_text="Menu")
    ).click()
    rentals_link = page.get_by_role("link", name="Locations", exact=True)
    expect(rentals_link).to_be_visible()
    rentals_link.click()

    expect(page).to_have_url(compile(r"^https?://[^/]+/locations/$"))
    expect(
        page.get_by_role("heading", name="Locations de comptoir", exact=True)
    ).to_be_visible()

    # Repérer la location active du seed, créée deux jours auparavant.
    rentals_table = page.locator("table tbody")
    expect(rentals_table).to_be_visible()
    rental_row = rentals_table.locator(
        "tr", has_text="Exemple Alice"
    ).filter(has_text="Étendue")
    expect(rental_row).to_have_count(1)
    expect(rental_row.get_by_text("Étendue", exact=True)).to_be_visible()

    # Vérifier que l'action est signalée comme impossible après 24 heures.
    rental_row.get_by_role("button", name="Actions").click()
    actions_menu = rental_row.locator(".action-dropdown")
    expect(actions_menu).to_be_visible()
    expect(
        actions_menu.get_by_text(
            "Annulation impossible : délai de 24 h dépassé", exact=True
        )
    ).to_be_visible()
    expect(
        actions_menu.get_by_role(
            "button", name="Annuler la location", exact=True
        )
    ).to_have_count(0)

    # Recharger la liste et vérifier que le statut n'a pas changé.
    page.reload()
    expect(page).to_have_url(compile(r"^https?://[^/]+/locations/$"))
    unchanged_rental_row = page.locator(
        "table tbody tr", has_text="Exemple Alice"
    ).filter(has_text="Étendue")
    expect(unchanged_rental_row).to_have_count(1)
    expect(unchanged_rental_row.get_by_text("Étendue", exact=True)).to_be_visible()
