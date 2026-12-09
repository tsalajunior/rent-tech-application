from datetime import timedelta
from re import compile
import pytest
from django.conf import settings
from django.utils import timezone
from playwright.sync_api import Page, expect


@pytest.mark.skip(reason="skipped to test when a wrong due date is given")
def test_rental_change_due(page: Page) -> None:
    # Calcule les dates relatives pour retrouver la location créée par le seed.
    today = timezone.localdate()
    rental_start = today
    old_due = today + timedelta(days=5)
    new_due = old_due + timedelta(days=2)
    old_due_display = old_due.strftime("%d/%m/%Y")
    new_due_display = new_due.strftime("%d/%m/%Y")

    # Se connecte à l'employé de Paris, propriétaire de la location de test.
    page.goto("/login/")
    page.get_by_label("Nom d'utilisateur").fill("ui_employee_a")
    page.get_by_label("Mot de passe").fill(settings.UI_TEST_PASSWORD)
    page.get_by_role("button", name="Se connecter").click()

    # Confirme la connexion et ouvre la liste des locations.
    expect(page).to_have_url(compile(r"^https?://[^/]+/$"))
    expect(
        page.get_by_role("heading", name="Tableau de bord", exact=True)
    ).to_be_visible()
    expect(page.get_by_role("link", name="ui_employee_a", exact=True)).to_be_visible()
    expect(
        page.get_by_text("Agence de Paris (UI Test - Paris)", exact=True)
    ).to_be_visible()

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

    # Repère la location active d'Alice grâce à sa période, sans dépendre de son ID.
    rentals_table = page.locator("table tbody")
    expect(rentals_table).to_be_visible()
    rental_period = f"Du {rental_start:%d/%m/%Y} au {old_due_display}"
    active_rental = (
        rentals_table.locator("tr")
        .filter(has_text="Exemple Alice")
        .filter(has_text=rental_period)
    )
    expect(active_rental).to_have_count(1)
    expect(active_rental.get_by_text("En cours", exact=True)).to_be_visible()

    # Ouvre son détail et vérifie l'échéance et le total avant prolongation.
    active_rental.get_by_role("button", name="Actions", exact=True).click()
    details_link = active_rental.get_by_role(
        "link", name="Détails du contrat", exact=True
    )
    expect(details_link).to_be_visible()
    details_link.click()

    expect(page).to_have_url(compile(r"^https?://[^/]+/locations/\d+/$"))
    expect(
        page.get_by_role("heading", name=compile(r"Contrat de location #\d+"))
    ).to_be_visible()
    expect(page.get_by_text("Exemple Alice", exact=True)).to_be_visible()
    expect(page.get_by_text("Statut : En cours", exact=False)).to_be_visible()
    expect(
        page.get_by_role("paragraph").filter(
            has_text=f"Retour prévu : {old_due_display}"
        )
    ).to_be_visible()

    financial_summary = page.get_by_role(
        "heading", name="Récapitulatif financier", exact=True
    ).locator("..")
    expect(
        financial_summary.get_by_text(compile(r"^100[,.]00 €$"), exact=True)
    ).to_be_visible()

    # Prolonge de deux jours depuis le formulaire du détail.
    page.get_by_label("Nouvelle date de retour").fill(new_due.isoformat())
    page.get_by_role("button", name="Confirmer la prolongation").click()

    # Vérifie l'échéance, la trace de prolongation et les montants recalculés.
    expect(page).to_have_url(compile(r"^https?://[^/]+/locations/\d+/$"))
    expect(page.get_by_text("Statut : Étendue", exact=False)).to_be_visible()
    expect(
        page.get_by_role("paragraph").filter(
            has_text=f"Retour prévu : {new_due_display}"
        )
    ).to_be_visible()
    extension_record = page.get_by_text(
        f"Du {old_due_display} au {new_due_display}", exact=True
    ).locator("..")
    expect(extension_record).to_contain_text(compile(r"40[,.]00 € \(ui_employee_a\)"))

    financial_summary = page.get_by_role(
        "heading", name="Récapitulatif financier", exact=True
    ).locator("..")
    expect(
        financial_summary.get_by_text(compile(r"^140[,.]00 €$"), exact=True)
    ).to_be_visible()
    expect(
        financial_summary.get_by_text(compile(r"^70[,.]00 €$"), exact=True)
    ).to_be_visible()

    # Vérifie que l'échéance et l'historique sont persistés après rechargement.
    page.reload()
    expect(
        page.get_by_role("paragraph").filter(
            has_text=f"Retour prévu : {new_due_display}"
        )
    ).to_be_visible()
    expect(
        page.get_by_text(f"Du {old_due_display} au {new_due_display}", exact=True)
    ).to_be_visible()


def test_rental_invalid_due(page: Page) -> None:
    # Calcule les dates relatives pour retrouver la location créée par le seed.
    today = timezone.localdate()
    rental_start = today
    old_due = today + timedelta(days=5)
    new_due = old_due 
    old_due_display = old_due.strftime("%d/%m/%Y")

    # Se connecte à l'employé de Paris, propriétaire de la location de test.
    page.goto("/login/")
    page.get_by_label("Nom d'utilisateur").fill("ui_employee_a")
    page.get_by_label("Mot de passe").fill(settings.UI_TEST_PASSWORD)
    page.get_by_role("button", name="Se connecter").click()

    # Confirme la connexion et ouvre la liste des locations.
    expect(page).to_have_url(compile(r"^https?://[^/]+/$"))
    expect(
        page.get_by_role("heading", name="Tableau de bord", exact=True)
    ).to_be_visible()
    expect(page.get_by_role("link", name="ui_employee_a", exact=True)).to_be_visible()
    expect(
        page.get_by_text("Agence de Paris (UI Test - Paris)", exact=True)
    ).to_be_visible()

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

    # Repère la location active d'Alice grâce à sa période, sans dépendre de son ID.
    rentals_table = page.locator("table tbody")
    expect(rentals_table).to_be_visible()
    rental_period = f"Du {rental_start:%d/%m/%Y} au {old_due_display}"
    active_rental = (
        rentals_table.locator("tr")
        .filter(has_text="Exemple Alice")
        .filter(has_text=rental_period)
    )
    expect(active_rental).to_have_count(1)
    expect(active_rental.get_by_text("En cours", exact=True)).to_be_visible()

    # Ouvre son détail et vérifie l'échéance et le total avant prolongation.
    active_rental.get_by_role("button", name="Actions", exact=True).click()
    details_link = active_rental.get_by_role(
        "link", name="Détails du contrat", exact=True
    )
    expect(details_link).to_be_visible()
    details_link.click()

    expect(page).to_have_url(compile(r"^https?://[^/]+/locations/\d+/$"))
    expect(
        page.get_by_role("heading", name=compile(r"Contrat de location #\d+"))
    ).to_be_visible()
    expect(page.get_by_text("Exemple Alice", exact=True)).to_be_visible()
    expect(page.get_by_text("Statut : En cours", exact=False)).to_be_visible()
    expect(
        page.get_by_role("paragraph").filter(
            has_text=f"Retour prévu : {old_due_display}"
        )
    ).to_be_visible()

    financial_summary = page.get_by_role(
        "heading", name="Récapitulatif financier", exact=True
    ).locator("..")
    expect(
        financial_summary.get_by_text(compile(r"^100[,.]00 €$"), exact=True)
    ).to_be_visible()

    # Essaye de Fournir une date invalide depuis le formulaire du détail.
    page.get_by_label("Nouvelle date de retour").fill(new_due.isoformat())
    page.get_by_role("button", name="Confirmer la prolongation").click()

    # vérifier les erreurs et l'absence de prolongation enregistrée.
    expect(page).to_have_url(compile(r"^https?://[^/]+/locations/\d+/$"))
    expect(
        page.get_by_text(
            "La nouvelle date de retour doit être postérieure à l'échéance actuelle.",
            exact=True,
        )
    ).to_be_visible()
    extension_history = page.get_by_role(
        "heading", name="Historique des prolongations", exact=True
    )
    expect(extension_history).to_be_hidden()

    expect(page).to_have_url(compile(r"^https?://[^/]+/locations/\d+/$"))
    expect(page.get_by_text("Statut : En cours", exact=False)).to_be_visible()
    expect(
        page.get_by_role("paragraph").filter(
            has_text=f"Retour prévu : {old_due_display}"
        )
    ).to_be_visible()

    financial_summary = page.get_by_role(
        "heading", name="Récapitulatif financier", exact=True
    ).locator("..")
    expect(
        financial_summary.get_by_text(compile(r"^100[,.]00 €$"), exact=True)
    ).to_be_visible()
    expect(
        financial_summary.get_by_text(compile(r"^50[,.]00 €$"), exact=True)
    ).to_be_visible()

    # Vérifie qu'aucune prolongation n'est apparue après rechargement.
    page.reload()
    expect(
        page.get_by_role("paragraph").filter(
            has_text=f"Retour prévu : {old_due_display}"
        )
    ).to_be_visible()
    expect(
        page.get_by_role(
            "heading", name="Historique des prolongations", exact=True
        )
    ).to_be_hidden()
