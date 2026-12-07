from datetime import timedelta
from re import compile

from django.conf import settings
from django.utils import timezone
from playwright.sync_api import Page, expect


def test_check_returned_rental_details(page: Page) -> None:
    # La fixture terminée est datée par rapport à aujourd'hui pour rester réutilisable.
    today = timezone.localdate()
    rental_start = today - timedelta(days=5)
    rental_due = today - timedelta(days=2)
    rental_return = today - timedelta(days=1)

    # Vérifie la connexion de l'employé de Lyon et l'accès à son tableau de bord.
    page.goto("/login/")

    page.get_by_label("Nom d'utilisateur").fill("ui_employee_b")
    page.get_by_label("Mot de passe").fill(settings.UI_TEST_PASSWORD)
    page.get_by_role("button", name="Se connecter").click()

    expect(page).to_have_url(compile(r"^http://[^/]+/$"))
    expect(
        page.get_by_role("heading", name="Tableau de bord", exact=True)
    ).to_be_visible()
    expect(page.get_by_role("link", name="ui_employee_b", exact=True)).to_be_visible()
    expect(
        page.get_by_text("Agence de Lyon (UI Test - Lyon)", exact=True)
    ).to_be_visible()

    # Ouvre la liste des locations depuis la navigation.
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

    rentals_table = page.locator("table tbody")
    expect(rentals_table).to_be_visible()

    # Identifie précisément la location terminée de la fixture, sans dépendre d'un ID.
    rental_period = f"Du {rental_start:%d/%m/%Y} au {rental_due:%d/%m/%Y}"
    ended_rental = (
        rentals_table.locator("tr")
        .filter(has_text="Exemple Chloe")
        .filter(has_text=rental_period)
    )
    expect(ended_rental).to_have_count(1)
    expect(ended_rental.get_by_text("Terminée", exact=True)).to_be_visible()

    # Ouvre le détail de cette location depuis son menu d'actions.
    ended_rental.get_by_role("button", name="Actions", exact=True).click()
    details_link = ended_rental.get_by_role(
        "link", name="Détails du contrat", exact=True
    )
    expect(details_link).to_be_visible()
    details_link.click()

    expect(page).to_have_url(compile(r"^https?://[^/]+/locations/\d+/$"))
    # Vérifie l'état terminé et la date réelle affichée dans le contrat.
    expect(
        page.get_by_role("heading", name=compile(r"Contrat de location #\d+"))
    ).to_be_visible()
    expect(
        page.get_by_role("paragraph").filter(has_text="Terminée")
    ).to_be_visible()
    expect(
        page.get_by_role("paragraph").filter(
            has_text=f"Retour réel : {rental_return:%d/%m/%Y}"
        )
    ).to_be_visible()

    # Vérifie que le contrat référence bien l'équipement retourné.
    expect(
        page.get_by_role("row").filter(has_text="UI-B-CAMERA-001")
    ).to_be_visible()

    # Vérifie le loyer, la caution et la pénalité d'un jour de retard.
    financial_summary = page.get_by_role(
        "heading", name="Récapitulatif financier", exact=True
    ).locator("..")
    expect(financial_summary.get_by_text("105,00 €", exact=True)).to_be_visible()
    expect(financial_summary.get_by_text("52,50 €", exact=True)).to_be_visible()
    penalty_row = financial_summary.get_by_text(
        "Pénalité de retard (10 % par jour) :", exact=True
    ).locator("..")
    expect(penalty_row).to_contain_text("10,50 €")

    # Vérifie la caution restante après déduction de la pénalité.
    reimbursement_summary = page.get_by_role(
        "heading", name="Remboursement à effectuer", exact=True
    ).locator("..")
    expect(
        reimbursement_summary.get_by_text("42,00 €", exact=True)
    ).to_be_visible()

    # Confirme que le statut et la date de retour persistent après rechargement.
    page.reload()
    expect(
        page.get_by_role("paragraph").filter(
            has_text=f"Retour réel : {rental_return:%d/%m/%Y}"
        )
    ).to_be_visible()

    # Vérifie que l'équipement est de nouveau proposé comme disponible.
    page.goto("/equipements/?q=UI-B-CAMERA-001")
    camera_row = page.get_by_role("row").filter(has_text="UI-B-CAMERA-001")
    expect(camera_row.get_by_text("Disponible", exact=True)).to_be_visible()
    page.reload()
    expect(camera_row.get_by_text("Disponible", exact=True)).to_be_visible()
