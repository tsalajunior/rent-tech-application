from re import compile

from django.conf import settings
from playwright.sync_api import Dialog, Page, expect


def test_cancel_rental(page: Page) -> None:
    # Se connecter avec le compte employé de l'agence de Paris.
    page.goto('/login/')

    page.get_by_label("Nom d'utilisateur").fill("ui_employee_a")
    page.get_by_label("Mot de passe").fill(settings.UI_TEST_PASSWORD)
    page.get_by_role("button", name="Se connecter").click()
    
    expect(page).to_have_url(compile(r"^http://[^/]+/$"))
    expect(page.get_by_role("heading", name="Tableau de bord", exact=True)).to_be_visible()
    expect(page.get_by_role("link", name="ui_employee_a", exact=True)).to_be_visible()
    expect(page.get_by_text(" Agence de Paris (UI Test - Paris) ", exact=True)).to_be_visible()

    # Ouvrir la liste des locations de l'agence.
    page.get_by_role("button", name="Menu").or_(page.locator("summary", has_text="Menu")).click()

    rentals_link = page.get_by_role("link", name="Locations", exact=True)
    expect(rentals_link).to_be_visible()
    rentals_link.click()

    expect(page).to_have_url(compile(r"^https?://[^/]+/locations/$"))
    expect(page.get_by_role("heading", name="Locations de comptoir", exact=True)).to_be_visible()
    
    # Repérer la location active utilisée par ce scénario.
    rentals_table = page.locator('table tbody')
    expect(rentals_table).to_be_visible()
    
    active_rental_row = rentals_table.locator(
        "tr", has_text="Exemple Bob"
    ).filter(has_text="En cours")
    expect(active_rental_row).to_have_count(1)
    rental_identifier = active_rental_row.locator("td").first.inner_text().strip()
    
    # Ouvrir les actions de la location et vérifier que l'annulation est proposée.
    actions_button = active_rental_row.get_by_role("button")
    expect(actions_button).to_be_visible()
    actions_button.click()
    
    actions_menu = active_rental_row.locator(".action-dropdown")
    cancel_link = actions_menu.get_by_role(
        "button", name="Annuler la location", exact=True
    )
    expect(cancel_link).to_be_visible()

    # Accepter la confirmation et vérifier son texte.
    captured_messages: list[str] = []
    
    def accept_cancel_dialog(dialog: Dialog) -> None:
        assert dialog.type == "confirm"
        captured_messages.append(dialog.message)
        dialog.accept()

    page.once("dialog", accept_cancel_dialog)
    cancel_link.click()

    assert len(captured_messages) == 1
    assert captured_messages[0].startswith(
        "Annuler dans les 24 heures suivant la création ?"
    )

    expect(page).to_have_url(compile(r"^https?://[^/]+/locations/$"))

    # Vérifier que la location est annulée et que l'action n'est plus disponible.
    cancelled_rental_row = rentals_table.locator(
        "tr", has_text=rental_identifier
    )
    expect(cancelled_rental_row.get_by_text("Annulée", exact=True)).to_be_visible()

    cancelled_rental_row.get_by_role("button", name="Actions").click()
    cancelled_actions_menu = cancelled_rental_row.locator(".action-dropdown")
    expect(cancelled_actions_menu).to_be_visible()
    expect(
        cancelled_actions_menu.get_by_role(
            "button", name="Annuler la location", exact=True
        )
    ).to_have_count(0)

    # Ouvrir le contrat annulé pour contrôler son état et son équipement.
    details_link = cancelled_actions_menu.get_by_role(
        "link", name="Détails du contrat", exact=True
    )
    details_link.click()

    expect(page).to_have_url(compile(r"^https?://[^/]+/locations/\d+/$"))
    expect(page.get_by_text("Annulée", exact=True)).to_be_visible()

    # Vérifier l'équipement associé et son tarif journalier.
    rental_equipment_row = page.get_by_role("row").filter(
        has_text="UI-A-HEADSET-001"
    )
    expect(rental_equipment_row).to_have_count(1)
    expect(rental_equipment_row).to_contain_text("Casque UI Paris")
    expect(rental_equipment_row).to_contain_text(compile(r"5[,.]00 € / jour"))

    # Vérifier le loyer total et le montant de la caution du contrat.
    financial_summary = page.get_by_role(
        "heading", name="Récapitulatif financier", exact=True
    ).locator("..")
    expect(financial_summary).to_contain_text(compile(r"15[,.]00 €"))
    expect(financial_summary).to_contain_text(compile(r"7[,.]50 €"))

    # Vérifier le remboursement de 90 % du loyer.
    reimbursement_summary = page.get_by_role(
        "heading", name="Remboursement à effectuer", exact=True
    ).locator("..")
    loan_refund_row = reimbursement_summary.get_by_text(
        "90 % du montant de location:", exact=True
    ).locator("..")
    expect(loan_refund_row).to_contain_text(compile(r"13[,.]50 €"))

    # Vérifier le remboursement intégral de la caution.
    deposit_refund_row = reimbursement_summary.get_by_text(
        "Caution à rembourser intégralement"
    ).locator("..")
    expect(deposit_refund_row).to_contain_text(compile(r"7[,.]50 €"))

    # Vérifier que l'équipement libéré est de nouveau disponible.
    page.goto("/equipements/?q=UI-A-HEADSET-001")
    equipment_row = page.get_by_role("row").filter(has_text="UI-A-HEADSET-001")
    expect(equipment_row).to_have_count(1)
    expect(equipment_row.get_by_text("Disponible", exact=True)).to_be_visible()
