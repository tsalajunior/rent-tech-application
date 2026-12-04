from re import compile
from playwright.sync_api import Page, expect


def test_user_can_not_sign_in_with_invalid_credentials(page: Page) -> None:
    page.goto("/login/")

    page.get_by_label("Nom d'utilisateur").fill("ui_employee_a")
    page.get_by_label("Mot de passe").fill("invalid_password")
    page.get_by_role("button", name="Se connecter").click()

    expect(page).to_have_url(compile(r"^http://[^/]+/login/$"))
    expect(
        page.get_by_role("heading", name="Connexion au comptoir", exact=True)
    ).to_be_visible()
    expect(
        page.get_by_text(
            "Nom d'utilisateur ou mot de passe incorrect. Veuillez réessayer.",
            exact=True,
        )
    ).to_be_visible()

    page.goto("/")
    expect(page).to_have_url(compile(r"^http://[^/]+/login/$"))
    expect(page.get_by_role("heading", name="Connexion au comptoir", exact=True)).to_be_visible()