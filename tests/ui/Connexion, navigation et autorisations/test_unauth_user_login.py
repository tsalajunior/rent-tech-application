from re import compile
from playwright.sync_api import Page, expect
from django.conf import settings


def test_unauth_user_login(page:Page) -> None:
    page.goto("/login/")

    expect(page).to_have_url(compile(r"^http://[^/]+/login/$"))
    expect(page.get_by_role("heading", name="Connexion au comptoir", exact=True)).to_be_visible()

    for path in ("/agences/", "/categories/", "/utilisateurs/", "/equipements/"):
        page.goto(path)
        expect(page).to_have_url(compile(r"^http://[^/]+/login/$"))
        expect(page.get_by_role("heading", name="Connexion au comptoir", exact=True)).to_be_visible()