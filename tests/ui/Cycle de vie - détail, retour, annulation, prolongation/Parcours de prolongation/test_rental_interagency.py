from datetime import timedelta
from re import compile

from django.conf import settings
from django.utils import timezone
from playwright.sync_api import Page, expect


def test_rental_interagency(page: Page) -> None:
    today = timezone.localdate()
    old_due = today + timedelta(days=5)
    new_due = old_due + timedelta(days=2)
    rental_period = f"Du {today:%d/%m/%Y} au {old_due:%d/%m/%Y}"

    # Récupère le lien d'une location active de Paris depuis l'interface de l'agence A.
    page.goto("/login/")
    page.get_by_label("Nom d'utilisateur").fill("ui_employee_a")
    page.get_by_label("Mot de passe").fill(settings.UI_TEST_PASSWORD)
    page.get_by_role("button", name="Se connecter").click()
    expect(page).to_have_url(compile(r"^https?://[^/]+/$"))
    expect(page.get_by_text("Agence de Paris (UI Test - Paris)", exact=True)).to_be_visible()

    page.goto("/locations/")
    expect(
        page.get_by_role("heading", name="Locations de comptoir", exact=True)
    ).to_be_visible()
    paris_rental = (
        page.locator("table tbody tr")
        .filter(has_text="Exemple Alice")
        .filter(has_text=rental_period)
    )
    expect(paris_rental).to_have_count(1)
    expect(paris_rental.get_by_text("En cours", exact=True)).to_be_visible()
    paris_rental.get_by_role("button", name="Actions", exact=True).click()
    paris_rental.get_by_role(
        "link", name="Détails du contrat", exact=True
    ).click()

    detail_url = page.url
    expect(page.get_by_text("Exemple Alice", exact=True)).to_be_visible()
    expect(
        page.get_by_role("paragraph").filter(
            has_text=f"Retour prévu : {old_due:%d/%m/%Y}"
        )
    ).to_be_visible()
    rental_id = detail_url.rstrip("/").rsplit("/", 1)[-1]
    extension_url = f"/locations/{rental_id}/prolonger/"

    # Change de compte et vérifie que l'employé de Lyon ne voit pas le détail parisien.
    page.get_by_role("button", name="Déconnexion").click()
    expect(page).to_have_url(compile(r"^https?://[^/]+/login/$"))
    page.get_by_label("Nom d'utilisateur").fill("ui_employee_b")
    page.get_by_label("Mot de passe").fill(settings.UI_TEST_PASSWORD)
    page.get_by_role("button", name="Se connecter").click()
    expect(page).to_have_url(compile(r"^https?://[^/]+/$"))
    expect(page.get_by_text("Agence de Lyon (UI Test - Lyon)", exact=True)).to_be_visible()

    page.goto(detail_url)
    expect(page).to_have_url(compile(r"^https?://[^/]+/locations/$"))
    expect(
        page.get_by_role("heading", name="Locations de comptoir", exact=True)
    ).to_be_visible()
    lyon_rentals = page.locator("table tbody tr")
    expect(lyon_rentals.filter(has_text="Exemple Chloe")).to_have_count(2)
    expect(lyon_rentals.filter(has_text="Exemple Alice")).to_have_count(0)
    expect(
        page.get_by_role("heading", name=compile(r"Contrat de location #\d+"))
    ).to_have_count(0)

    # Envoie un POST direct, comme une tentative de prolongation sans accès au formulaire.
    csrf_token = page.locator(
        'form[action="/logout/"] input[name="csrfmiddlewaretoken"]'
    ).first.get_attribute("value")
    assert csrf_token is not None
    post_result = page.evaluate(
        """async ({url, csrfToken, newDue}) => {
            const response = await fetch(url, {
                method: "POST",
                credentials: "same-origin",
                headers: {
                    "Content-Type": "application/x-www-form-urlencoded",
                    "X-CSRFToken": csrfToken,
                },
                body: new URLSearchParams({nouvelle_date: newDue}),
            });
            return {
                status: response.status,
                url: response.url,
                body: await response.text(),
            };
        }""",
        {
            "url": extension_url,
            "csrfToken": csrf_token,
            "newDue": new_due.isoformat(),
        },
    )
    assert post_result["status"] == 200
    assert post_result["url"].endswith("/locations/")
    assert "Accès non autorisé." in post_result["body"]

    # Vérifie avec l'employé A que le POST refusé n'a rien modifié.
    page.get_by_role("button", name="Déconnexion").click()
    expect(page).to_have_url(compile(r"^https?://[^/]+/login/$"))
    page.get_by_label("Nom d'utilisateur").fill("ui_employee_a")
    page.get_by_label("Mot de passe").fill(settings.UI_TEST_PASSWORD)
    page.get_by_role("button", name="Se connecter").click()
    page.goto(detail_url)

    expect(page.get_by_text("Exemple Alice", exact=True)).to_be_visible()
    expect(page.get_by_text("Statut : En cours", exact=False)).to_be_visible()
    expect(
        page.get_by_role("paragraph").filter(
            has_text=f"Retour prévu : {old_due:%d/%m/%Y}"
        )
    ).to_be_visible()
    expect(
        page.get_by_role("heading", name="Historique des prolongations", exact=True)
    ).to_be_hidden()
